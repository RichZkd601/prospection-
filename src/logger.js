const pino = require('pino');
const config = require('./config');

const logger = pino({
  level: config.isTest ? 'silent' : process.env.LOG_LEVEL || 'info',
  redact: ['req.headers.cookie', 'password', 'password_hash'],
});

module.exports = logger;
