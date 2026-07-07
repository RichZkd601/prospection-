const db = require('../db');

function consigner(type, userId = null, payload = null) {
  db.prepare(
    'INSERT INTO evenements (user_id, type, payload) VALUES (?, ?, ?)'
  ).run(userId, type, payload ? JSON.stringify(payload) : null);
}

module.exports = { consigner };
