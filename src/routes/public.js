const express = require('express');

const router = express.Router();

router.get('/', (req, res) => {
  res.render('public/landing');
});

router.get('/academie', (req, res) => {
  res.render('public/academie');
});

router.get('/sas', (req, res) => {
  res.render('public/sas');
});

router.get('/cgu', (req, res) => {
  res.render('public/cgu');
});

router.get('/confidentialite', (req, res) => {
  res.render('public/confidentialite');
});

module.exports = router;
