// Seed minimal pour la Phase 0 : crée le compte admin à partir des
// variables d'environnement ADMIN_EMAIL / ADMIN_PASSWORD.
// Le seed de démonstration complet (freelances, commerciaux, binôme, deals)
// sera ajouté en Phase 4 (section 11 du cahier des charges).
const { runMigrations } = require('../src/db/migrate');
const config = require('../src/config');
const users = require('../src/services/users');
const logger = require('../src/logger');

function seed() {
  runMigrations();

  if (!config.adminEmail || !config.adminPassword) {
    logger.warn('ADMIN_EMAIL / ADMIN_PASSWORD non définis : aucun admin créé.');
    return;
  }

  const existant = users.trouverParEmail(config.adminEmail);
  if (existant) {
    logger.info({ email: config.adminEmail }, 'Compte admin déjà existant.');
    return;
  }

  const admin = users.creerUtilisateur({
    role: 'admin',
    email: config.adminEmail,
    motDePasse: config.adminPassword,
    prenom: 'Admin',
    nom: 'La Passerelle',
  });

  logger.info({ id: admin.id, email: admin.email }, 'Compte admin créé.');
}

if (require.main === module) {
  seed();
}

module.exports = { seed };
