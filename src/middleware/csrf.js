const crypto = require('node:crypto');

function attacherCsrf(req, res, next) {
  if (!req.session.csrfToken) {
    req.session.csrfToken = crypto.randomBytes(32).toString('hex');
  }
  res.locals.csrfToken = req.session.csrfToken;
  next();
}

const METHODES_PROTEGEES = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

function verifierCsrf(req, res, next) {
  if (!METHODES_PROTEGEES.has(req.method)) return next();

  const jeton = req.body && req.body._csrf;
  if (!jeton || jeton !== req.session.csrfToken) {
    return res.status(403).render('errors/403');
  }
  next();
}

module.exports = { attacherCsrf, verifierCsrf };
