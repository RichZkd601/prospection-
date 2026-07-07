const express = require('express');
const { z } = require('zod');
const users = require('../services/users');
const events = require('../services/events');
const emails = require('../services/emails');
const config = require('../config');

const router = express.Router();

function redirectionTableauDeBord(role) {
  if (role === 'admin') return '/app/admin';
  if (role === 'commercial') return '/app/c';
  return '/app/f';
}

const inscriptionSchema = z.object({
  role: z.enum(['freelance', 'commercial']),
  email: z.string().email(),
  motDePasse: z.string().min(10, 'Le mot de passe doit contenir au moins 10 caractères.'),
  prenom: z.string().trim().min(1),
  nom: z.string().trim().min(1),
});

router.get('/inscription', (req, res) => {
  res.render('auth/inscription', { erreur: null, role: req.query.role || 'freelance' });
});

router.post('/inscription', (req, res) => {
  const resultat = inscriptionSchema.safeParse(req.body);
  if (!resultat.success) {
    return res.status(400).render('auth/inscription', {
      erreur: resultat.error.issues[0].message,
      role: req.body.role || 'freelance',
    });
  }

  const { role, email, motDePasse, prenom, nom } = resultat.data;

  let user;
  try {
    user = users.creerUtilisateur({ role, email, motDePasse, prenom, nom });
  } catch (err) {
    if (err.code === 'EMAIL_EXISTANT') {
      return res.status(409).render('auth/inscription', { erreur: err.message, role });
    }
    throw err;
  }

  events.consigner('inscription', user.id, { role });
  req.session.userId = user.id;
  res.redirect(redirectionTableauDeBord(user.role));
});

const connexionSchema = z.object({
  email: z.string().email(),
  motDePasse: z.string().min(1),
});

router.get('/connexion', (req, res) => {
  res.render('auth/connexion', { erreur: null });
});

router.post('/connexion', (req, res) => {
  const resultat = connexionSchema.safeParse(req.body);
  if (!resultat.success) {
    return res.status(400).render('auth/connexion', { erreur: 'Identifiants invalides.' });
  }

  const { email, motDePasse } = resultat.data;
  const user = users.trouverParEmail(email);

  if (!user || !users.verifierMotDePasse(user, motDePasse)) {
    return res.status(401).render('auth/connexion', { erreur: 'Identifiants invalides.' });
  }

  req.session.userId = user.id;
  res.redirect(redirectionTableauDeBord(user.role));
});

router.post('/deconnexion', (req, res) => {
  req.session.destroy(() => {
    res.redirect('/');
  });
});

const oubliSchema = z.object({ email: z.string().email() });

router.get('/mot-de-passe-oublie', (req, res) => {
  res.render('auth/mot-de-passe-oublie', { envoye: false });
});

router.post('/mot-de-passe-oublie', async (req, res) => {
  const resultat = oubliSchema.safeParse(req.body);
  if (resultat.success) {
    const user = users.trouverParEmail(resultat.data.email);
    if (user) {
      const token = users.genererTokenReinitialisation(user);
      const lien = `${config.baseUrl}/reinitialiser-mot-de-passe?token=${token}`;
      await emails.envoyer({
        to: user.email,
        subject: 'Réinitialisation de votre mot de passe',
        html: `<p>Cliquez sur ce lien pour réinitialiser votre mot de passe (valable 1h) : <a href="${lien}">${lien}</a></p>`,
      });
      events.consigner('mot_de_passe_oublie', user.id);
    }
  }
  // Message identique que l'email existe ou non, pour ne pas révéler les comptes existants.
  res.render('auth/mot-de-passe-oublie', { envoye: true });
});

const reinitialisationSchema = z.object({
  token: z.string().min(1),
  motDePasse: z.string().min(10, 'Le mot de passe doit contenir au moins 10 caractères.'),
});

router.get('/reinitialiser-mot-de-passe', (req, res) => {
  const user = users.verifierTokenReinitialisation(req.query.token || '');
  res.render('auth/reinitialiser', {
    token: req.query.token || '',
    valide: Boolean(user),
    erreur: null,
  });
});

router.post('/reinitialiser-mot-de-passe', (req, res) => {
  const resultat = reinitialisationSchema.safeParse(req.body);
  if (!resultat.success) {
    return res.status(400).render('auth/reinitialiser', {
      token: req.body.token || '',
      valide: true,
      erreur: resultat.error.issues[0].message,
    });
  }

  const { token, motDePasse } = resultat.data;
  const user = users.verifierTokenReinitialisation(token);
  if (!user) {
    return res.status(400).render('auth/reinitialiser', {
      token,
      valide: false,
      erreur: 'Ce lien de réinitialisation est invalide ou expiré.',
    });
  }

  users.changerMotDePasse(user.id, motDePasse);
  events.consigner('mot_de_passe_reinitialise', user.id);
  res.redirect('/connexion');
});

module.exports = router;
