function requireRole(...roles) {
  return function roleMiddleware(req, res, next) {
    if (!req.user) {
      return res.redirect('/connexion');
    }
    if (!roles.includes(req.user.role)) {
      return res.status(403).render('errors/403');
    }
    next();
  };
}

module.exports = { requireRole };
