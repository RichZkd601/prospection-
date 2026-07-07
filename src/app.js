const path = require('node:path');
const express = require('express');
const helmet = require('helmet');
const session = require('express-session');
const rateLimit = require('express-rate-limit');
const config = require('./config');
const db = require('./db');
const { attacherUtilisateur } = require('./middleware/auth');
const { attacherCsrf, verifierCsrf } = require('./middleware/csrf');
const { notFound, errorHandler } = require('./middleware/errors');

const publicRoutes = require('./routes/public');
const authRoutes = require('./routes/auth');
const freelanceRoutes = require('./routes/freelance');
const commercialRoutes = require('./routes/commercial');
const adminRoutes = require('./routes/admin');

const SqliteStore = require('better-sqlite3-session-store')(session);

function creerApp() {
  const app = express();

  app.set('view engine', 'ejs');
  app.set('views', path.join(__dirname, 'views'));
  app.set('trust proxy', 1);

  app.use(helmet());
  app.use(express.static(path.join(__dirname, '..', 'public')));
  app.use(express.urlencoded({ extended: true }));

  app.use(
    session({
      store: new SqliteStore({ client: db, expired: { clear: true, intervalMs: 15 * 60 * 1000 } }),
      secret: config.sessionSecret,
      resave: false,
      saveUninitialized: false,
      cookie: {
        httpOnly: true,
        secure: config.env === 'production',
        sameSite: 'lax',
        maxAge: 30 * 24 * 60 * 60 * 1000,
      },
    })
  );

  app.use(attacherUtilisateur);
  app.use(attacherCsrf);

  if (!config.isTest) {
    const limiteAuth = rateLimit({ windowMs: 60 * 1000, max: 10, standardHeaders: true, legacyHeaders: false });
    const limiteGlobale = rateLimit({ windowMs: 60 * 1000, max: 100, standardHeaders: true, legacyHeaders: false });

    app.use(limiteGlobale);
    app.use(['/connexion', '/inscription', '/mot-de-passe-oublie', '/reinitialiser-mot-de-passe'], limiteAuth);
  }

  app.use(verifierCsrf);

  app.use('/', publicRoutes);
  app.use('/', authRoutes);
  app.use('/app/f', freelanceRoutes);
  app.use('/app/c', commercialRoutes);
  app.use('/app/admin', adminRoutes);

  app.use(notFound);
  app.use(errorHandler);

  return app;
}

module.exports = creerApp;
