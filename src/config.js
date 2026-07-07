const path = require('node:path');
require('dotenv').config();

const isTest = process.env.NODE_ENV === 'test';

function required(name, fallbackForTest) {
  const value = process.env[name];
  if (value) return value;
  if (isTest && fallbackForTest !== undefined) return fallbackForTest;
  throw new Error(`Variable d'environnement manquante : ${name}`);
}

const config = {
  env: process.env.NODE_ENV || 'development',
  isTest,
  port: Number(process.env.PORT) || 3000,
  baseUrl: process.env.BASE_URL || 'http://localhost:3000',
  databasePath: process.env.DATABASE_PATH || path.join(process.cwd(), 'data', 'passerelle.db'),
  sessionSecret: required('SESSION_SECRET', 'secret-de-test-ne-pas-utiliser-en-production'),
  uploadDir: process.env.UPLOAD_DIR || path.join(process.cwd(), 'uploads'),
  stripe: {
    secretKey: process.env.STRIPE_SECRET_KEY || '',
    webhookSecret: process.env.STRIPE_WEBHOOK_SECRET || '',
    priceSas: process.env.STRIPE_PRICE_SAS || '',
    priceAcademie: process.env.STRIPE_PRICE_ACADEMIE || '',
    priceAbonnement: process.env.STRIPE_PRICE_ABONNEMENT || '',
  },
  resendApiKey: process.env.RESEND_API_KEY || '',
  emailFrom: process.env.EMAIL_FROM || 'LA PASSERELLE <no-reply@example.com>',
  adminEmail: process.env.ADMIN_EMAIL || '',
  adminPassword: process.env.ADMIN_PASSWORD || '',
  adminCalendlyUrl: process.env.ADMIN_CALENDLY_URL || 'https://calendly.com/tomeomaspro/45minutes',
};

module.exports = config;
