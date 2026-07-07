const users = require('../services/users');

function attacherUtilisateur(req, res, next) {
  if (req.session && req.session.userId) {
    const user = users.trouverParId(req.session.userId);
    if (user && !user.suspendu) {
      req.user = user;
    } else if (user && user.suspendu) {
      req.user = user; // connexion en lecture seule, cf. règle 10
    } else {
      req.session.userId = null;
    }
  }
  res.locals.user = req.user || null;
  next();
}

function requireAuth(req, res, next) {
  if (!req.user) {
    return res.redirect('/connexion');
  }
  next();
}

module.exports = { attacherUtilisateur, requireAuth };
