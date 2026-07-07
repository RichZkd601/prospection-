const express = require('express');
const { requireAuth } = require('../middleware/auth');
const { requireRole } = require('../middleware/roles');

const router = express.Router();

router.use(requireAuth, requireRole('admin'));

router.get('/', (req, res) => {
  res.render('admin/dashboard', { user: req.user });
});

module.exports = router;
