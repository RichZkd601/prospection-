const path = require('node:path');
const os = require('node:os');
const fs = require('node:fs');
const request = require('supertest');

const dbPath = path.join(
  os.tmpdir(),
  `passerelle-test-${Date.now()}-${Math.random().toString(36).slice(2)}.db`
);

process.env.NODE_ENV = 'test';
process.env.SESSION_SECRET = 'secret-de-test-phase-0';
process.env.DATABASE_PATH = dbPath;
process.env.ADMIN_EMAIL = 'admin@passerelle.test';
process.env.ADMIN_PASSWORD = 'motdepasseadmin123';

const { runMigrations } = require('../src/db/migrate');
const creerApp = require('../src/app');
const users = require('../src/services/users');
const { seed } = require('../scripts/seed');

let app;

function extraireCsrf(html) {
  const match = html.match(/name="_csrf" value="([^"]+)"/);
  if (!match) throw new Error('Jeton CSRF introuvable dans la page.');
  return match[1];
}

beforeAll(() => {
  runMigrations();
  seed();
  app = creerApp();
});

afterAll(() => {
  for (const suffixe of ['', '-wal', '-shm']) {
    fs.rmSync(`${dbPath}${suffixe}`, { force: true });
  }
});

describe("Inscription, connexion et déconnexion", () => {
  it('permet à un freelance de créer un compte, accéder à son espace puis se déconnecter', async () => {
    const agent = request.agent(app);

    const pageInscription = await agent.get('/inscription');
    const csrfToken = extraireCsrf(pageInscription.text);

    const inscription = await agent.post('/inscription').type('form').send({
      _csrf: csrfToken,
      role: 'freelance',
      prenom: 'Alice',
      nom: 'Dupont',
      email: 'alice@example.com',
      motDePasse: 'motdepasseSolide1',
    });

    expect(inscription.status).toBe(302);
    expect(inscription.headers.location).toBe('/app/f');

    const dashboard = await agent.get('/app/f');
    expect(dashboard.status).toBe(200);
    expect(dashboard.text).toContain('Alice');

    const csrfDeconnexion = extraireCsrf(dashboard.text);
    const deconnexion = await agent.post('/deconnexion').type('form').send({ _csrf: csrfDeconnexion });
    expect(deconnexion.status).toBe(302);

    const dashboardApresDeconnexion = await agent.get('/app/f');
    expect(dashboardApresDeconnexion.status).toBe(302);
    expect(dashboardApresDeconnexion.headers.location).toBe('/connexion');
  });

  it('permet à un commercial de créer un compte et accéder à son espace', async () => {
    const agent = request.agent(app);

    const pageInscription = await agent.get('/inscription');
    const csrfToken = extraireCsrf(pageInscription.text);

    const inscription = await agent.post('/inscription').type('form').send({
      _csrf: csrfToken,
      role: 'commercial',
      prenom: 'Bruno',
      nom: 'Martin',
      email: 'bruno@example.com',
      motDePasse: 'motdepasseSolide2',
    });

    expect(inscription.status).toBe(302);
    expect(inscription.headers.location).toBe('/app/c');

    const dashboard = await agent.get('/app/c');
    expect(dashboard.status).toBe(200);
    expect(dashboard.text).toContain('Bruno');
  });

  it('refuse une inscription avec un email déjà utilisé', async () => {
    const agent = request.agent(app);
    const pageInscription = await agent.get('/inscription');
    const csrfToken = extraireCsrf(pageInscription.text);

    const inscription = await agent.post('/inscription').type('form').send({
      _csrf: csrfToken,
      role: 'freelance',
      prenom: 'Alice',
      nom: 'Dupont',
      email: 'alice@example.com',
      motDePasse: 'autreMotDePasse1',
    });

    expect(inscription.status).toBe(409);
  });

  it("refuse l'accès à l'espace admin pour un freelance (403)", async () => {
    const agent = request.agent(app);
    const pageConnexion = await agent.get('/connexion');
    const csrfToken = extraireCsrf(pageConnexion.text);

    await agent.post('/connexion').type('form').send({
      _csrf: csrfToken,
      email: 'alice@example.com',
      motDePasse: 'motdepasseSolide1',
    });

    const reponse = await agent.get('/app/admin');
    expect(reponse.status).toBe(403);
  });

  it("laisse l'admin seedé accéder à /app/admin", async () => {
    const agent = request.agent(app);
    const pageConnexion = await agent.get('/connexion');
    const csrfToken = extraireCsrf(pageConnexion.text);

    const connexion = await agent.post('/connexion').type('form').send({
      _csrf: csrfToken,
      email: 'admin@passerelle.test',
      motDePasse: 'motdepasseadmin123',
    });

    expect(connexion.status).toBe(302);
    expect(connexion.headers.location).toBe('/app/admin');

    const dashboard = await agent.get('/app/admin');
    expect(dashboard.status).toBe(200);
  });

  it('refuse la connexion avec un mauvais mot de passe', async () => {
    const agent = request.agent(app);
    const pageConnexion = await agent.get('/connexion');
    const csrfToken = extraireCsrf(pageConnexion.text);

    const connexion = await agent.post('/connexion').type('form').send({
      _csrf: csrfToken,
      email: 'alice@example.com',
      motDePasse: 'mauvaisMotDePasse',
    });

    expect(connexion.status).toBe(401);
  });
});

describe('Réinitialisation du mot de passe', () => {
  it('permet de réinitialiser le mot de passe via un lien signé à usage unique', async () => {
    const utilisateur = users.trouverParEmail('bruno@example.com');
    const token = users.genererTokenReinitialisation(utilisateur);

    const agent = request.agent(app);
    const pageReset = await agent.get(`/reinitialiser-mot-de-passe?token=${token}`);
    expect(pageReset.status).toBe(200);
    const csrfToken = extraireCsrf(pageReset.text);

    const reset = await agent.post('/reinitialiser-mot-de-passe').type('form').send({
      _csrf: csrfToken,
      token,
      motDePasse: 'nouveauMotDePasse1',
    });
    expect(reset.status).toBe(302);
    expect(reset.headers.location).toBe('/connexion');

    // Ancien mot de passe refusé
    const pageConnexion1 = await agent.get('/connexion');
    const csrf1 = extraireCsrf(pageConnexion1.text);
    const ancienEchoue = await agent.post('/connexion').type('form').send({
      _csrf: csrf1,
      email: 'bruno@example.com',
      motDePasse: 'motdepasseSolide2',
    });
    expect(ancienEchoue.status).toBe(401);

    // Nouveau mot de passe accepté
    const pageConnexion2 = await agent.get('/connexion');
    const csrf2 = extraireCsrf(pageConnexion2.text);
    const nouveauReussi = await agent.post('/connexion').type('form').send({
      _csrf: csrf2,
      email: 'bruno@example.com',
      motDePasse: 'nouveauMotDePasse1',
    });
    expect(nouveauReussi.status).toBe(302);

    // Le jeton est à usage unique : une seconde utilisation échoue
    const rejeu = await agent.post('/reinitialiser-mot-de-passe').type('form').send({
      _csrf: csrf2,
      token,
      motDePasse: 'encoreUnAutreMdp1',
    });
    expect(rejeu.status).toBe(400);
  });

  it('rejette un jeton de réinitialisation invalide', async () => {
    const agent = request.agent(app);
    const pageReset = await agent.get('/reinitialiser-mot-de-passe?token=jeton-invalide');
    expect(pageReset.status).toBe(200);
    expect(pageReset.text).toContain('invalide ou expiré');
  });
});
