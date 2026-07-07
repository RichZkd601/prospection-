const config = require('../config');
const logger = require('../logger');

// Envoi transactionnel via Resend. En l'absence de clé API (dev/test),
// l'email est simplement journalisé — utile en Phase 0 avant le câblage
// complet des templates (Phase 1, section 8 du cahier des charges).
async function envoyer({ to, subject, html }) {
  if (!config.resendApiKey) {
    logger.info({ to, subject }, 'Email (mode dev, non envoyé)');
    return { envoye: false };
  }

  const { Resend } = require('resend');
  const resend = new Resend(config.resendApiKey);
  await resend.emails.send({ from: config.emailFrom, to, subject, html });
  return { envoye: true };
}

module.exports = { envoyer };
