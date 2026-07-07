const { runMigrations } = require('./db/migrate');
const creerApp = require('./app');
const config = require('./config');
const logger = require('./logger');

runMigrations();

const app = creerApp();

app.listen(config.port, () => {
  logger.info({ port: config.port }, 'La Passerelle démarrée');
});
