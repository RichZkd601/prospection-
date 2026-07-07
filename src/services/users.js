const crypto = require('node:crypto');
const bcrypt = require('bcrypt');
const db = require('../db');
const config = require('../config');

const BCRYPT_ROUNDS = 12;
const RESET_TOKEN_TTL_MS = 60 * 60 * 1000; // 1h, cf. section 10 du cahier des charges

function trouverParEmail(email) {
  return db
    .prepare('SELECT * FROM users WHERE email = ? COLLATE NOCASE')
    .get(email);
}

function trouverParId(id) {
  return db.prepare('SELECT * FROM users WHERE id = ?').get(id);
}

function creerUtilisateur({ role, email, motDePasse, prenom, nom }) {
  if (trouverParEmail(email)) {
    const err = new Error('Cet email est déjà utilisé.');
    err.code = 'EMAIL_EXISTANT';
    throw err;
  }

  const passwordHash = bcrypt.hashSync(motDePasse, BCRYPT_ROUNDS);

  const inserer = db.transaction(() => {
    const info = db
      .prepare(
        `INSERT INTO users (role, email, password_hash, prenom, nom)
         VALUES (?, ?, ?, ?, ?)`
      )
      .run(role, email, passwordHash, prenom, nom);

    const userId = info.lastInsertRowid;

    if (role === 'freelance') {
      db.prepare('INSERT INTO freelance_profiles (user_id) VALUES (?)').run(userId);
    } else if (role === 'commercial') {
      db.prepare('INSERT INTO commercial_profiles (user_id) VALUES (?)').run(userId);
    }

    return userId;
  });

  const userId = inserer();
  return trouverParId(userId);
}

function verifierMotDePasse(user, motDePasse) {
  return bcrypt.compareSync(motDePasse, user.password_hash);
}

function changerMotDePasse(userId, motDePasse) {
  const passwordHash = bcrypt.hashSync(motDePasse, BCRYPT_ROUNDS);
  db.prepare('UPDATE users SET password_hash = ? WHERE id = ?').run(passwordHash, userId);
}

// Token signé, à usage unique et à durée limitée, sans table dédiée :
// il embarque un fragment du hash de mot de passe courant, donc il est
// automatiquement invalidé dès que le mot de passe change.
function genererTokenReinitialisation(user) {
  const expiration = Date.now() + RESET_TOKEN_TTL_MS;
  const signature = signer(user.id, expiration, user.password_hash);
  const payload = `${user.id}.${expiration}.${signature}`;
  return Buffer.from(payload, 'utf8').toString('base64url');
}

function verifierTokenReinitialisation(token) {
  let payload;
  try {
    payload = Buffer.from(token, 'base64url').toString('utf8');
  } catch {
    return null;
  }

  const [userIdRaw, expirationRaw, signature] = payload.split('.');
  const userId = Number(userIdRaw);
  const expiration = Number(expirationRaw);
  if (!userId || !expiration || !signature) return null;
  if (Date.now() > expiration) return null;

  const user = trouverParId(userId);
  if (!user) return null;

  const attendu = signer(userId, expiration, user.password_hash);
  const signatureBuf = Buffer.from(signature);
  const attenduBuf = Buffer.from(attendu);
  if (signatureBuf.length !== attenduBuf.length) return null;
  if (!crypto.timingSafeEqual(signatureBuf, attenduBuf)) return null;

  return user;
}

function signer(userId, expiration, passwordHash) {
  return crypto
    .createHmac('sha256', config.sessionSecret)
    .update(`${userId}.${expiration}.${passwordHash}`)
    .digest('hex');
}

module.exports = {
  trouverParEmail,
  trouverParId,
  creerUtilisateur,
  verifierMotDePasse,
  changerMotDePasse,
  genererTokenReinitialisation,
  verifierTokenReinitialisation,
};
