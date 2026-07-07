const express = require('express');
const { requireAuth } = require('../middleware/auth');
const { requireRole } = require('../middleware/roles');

const router = express.Router();

router.use(requireAuth, requireRole('freelance'));

router.get('/', (req, res) => {
  res.render('freelance/dashboard', { user: req.user });
});

module.exports = router;
