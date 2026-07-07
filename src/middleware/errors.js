const logger = require('../logger');

function notFound(req, res) {
  res.status(404).render('errors/404');
}

function errorHandler(err, req, res, _next) {
  logger.error({ err, path: req.path }, 'Erreur non gérée');
  res.status(err.status || 500).render('errors/500');
}

module.exports = { notFound, errorHandler };
