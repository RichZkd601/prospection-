const fs = require('node:fs');
const path = require('node:path');
const db = require('./index');
const logger = require('../logger');

const MIGRATIONS_DIR = path.join(__dirname, 'migrations');

function ensureMigrationsTable() {
  db.exec(`
    CREATE TABLE IF NOT EXISTS schema_migrations (
      nom TEXT PRIMARY KEY,
      appliquee_le TEXT NOT NULL DEFAULT (datetime('now'))
    )
  `);
}

function runMigrations() {
  ensureMigrationsTable();

  const applied = new Set(
    db.prepare('SELECT nom FROM schema_migrations').all().map((row) => row.nom)
  );

  const files = fs
    .readdirSync(MIGRATIONS_DIR)
    .filter((file) => file.endsWith('.sql'))
    .sort();

  for (const file of files) {
    if (applied.has(file)) continue;
    const sql = fs.readFileSync(path.join(MIGRATIONS_DIR, file), 'utf8');
    const runMigration = db.transaction(() => {
      db.exec(sql);
      db.prepare('INSERT INTO schema_migrations (nom) VALUES (?)').run(file);
    });
    runMigration();
    logger.info({ migration: file }, 'Migration appliquée');
  }
}

if (require.main === module) {
  runMigrations();
  logger.info('Migrations terminées');
}

module.exports = { runMigrations };
