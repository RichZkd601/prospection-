const express = require('express');
const { requireAuth } = require('../middleware/auth');
const { requireRole } = require('../middleware/roles');

const router = express.Router();

router.use(requireAuth, requireRole('commercial'));

router.get('/', (req, res) => {
  res.render('commercial/dashboard', { user: req.user });
});

module.exports = router;
