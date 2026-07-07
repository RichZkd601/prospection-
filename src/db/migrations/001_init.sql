CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  role TEXT NOT NULL CHECK(role IN ('freelance','commercial','admin')),
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  prenom TEXT NOT NULL,
  nom TEXT NOT NULL,
  telephone TEXT,
  linkedin_url TEXT,
  photo_path TEXT,
  statut TEXT NOT NULL DEFAULT 'inscrit',
  email_verifie_at TEXT,
  cree_le TEXT NOT NULL DEFAULT (datetime('now')),
  suspendu INTEGER NOT NULL DEFAULT 0,
  suspension_motif TEXT
);

CREATE TABLE freelance_profiles (
  user_id INTEGER PRIMARY KEY REFERENCES users(id),
  metier TEXT CHECK(metier IN ('graphiste','developpeur','autre')),
  offre_titre TEXT,
  offre_description TEXT,
  panier_moyen INTEGER,
  taux_commission INTEGER NOT NULL DEFAULT 20,
  kit_commercial_path TEXT,
  calendly_url TEXT,
  aligne_alumni INTEGER NOT NULL DEFAULT 0,
  sas_termine_at TEXT,
  visible_annuaire INTEGER NOT NULL DEFAULT 0,
  abonnement_gratuit_jusqua TEXT
);

CREATE TABLE commercial_profiles (
  user_id INTEGER PRIMARY KEY REFERENCES users(id),
  bio TEXT,
  experience_vente TEXT CHECK(experience_vente IN ('debutant','intermediaire','confirme')),
  dispo_heures_semaine INTEGER,
  academie_terminee_at TEXT,
  certifie_at TEXT,
  certification_notes TEXT,
  max_freelances INTEGER NOT NULL DEFAULT 3,
  visible_annuaire INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE formations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE CHECK(slug IN ('sas','academie')),
  titre TEXT NOT NULL
);

CREATE TABLE modules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  formation_id INTEGER NOT NULL REFERENCES formations(id),
  ordre INTEGER NOT NULL,
  titre TEXT NOT NULL
);

CREATE TABLE lecons (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  module_id INTEGER NOT NULL REFERENCES modules(id),
  ordre INTEGER NOT NULL,
  titre TEXT NOT NULL,
  video_embed_url TEXT,
  contenu_html TEXT,
  duree_minutes INTEGER
);

CREATE TABLE progression (
  user_id INTEGER NOT NULL REFERENCES users(id),
  lecon_id INTEGER NOT NULL REFERENCES lecons(id),
  terminee_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (user_id, lecon_id)
);

CREATE TABLE codes_invitation (
  code TEXT PRIMARY KEY,
  type TEXT NOT NULL DEFAULT 'alumni',
  utilise_par INTEGER REFERENCES users(id),
  utilise_at TEXT,
  cree_le TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE demandes_contact (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  freelance_id INTEGER NOT NULL REFERENCES users(id),
  commercial_id INTEGER NOT NULL REFERENCES users(id),
  message TEXT NOT NULL,
  statut TEXT NOT NULL DEFAULT 'envoyee'
    CHECK(statut IN ('envoyee','acceptee','refusee','expiree')),
  cree_le TEXT NOT NULL DEFAULT (datetime('now')),
  repondu_at TEXT
);

CREATE TABLE binomes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  freelance_id INTEGER NOT NULL REFERENCES users(id),
  commercial_id INTEGER NOT NULL REFERENCES users(id),
  demande_id INTEGER REFERENCES demandes_contact(id),
  statut TEXT NOT NULL DEFAULT 'essai'
    CHECK(statut IN ('essai','actif','termine','litige')),
  essai_debut TEXT NOT NULL DEFAULT (datetime('now')),
  essai_fin TEXT,
  objectif_prospection TEXT,
  demarre_le TEXT NOT NULL DEFAULT (datetime('now')),
  termine_le TEXT,
  motif_fin TEXT
);

CREATE TABLE deals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  binome_id INTEGER NOT NULL REFERENCES binomes(id),
  declare_par INTEGER NOT NULL REFERENCES users(id),
  client_nom TEXT NOT NULL,
  montant INTEGER NOT NULL,
  statut TEXT NOT NULL DEFAULT 'signe'
    CHECK(statut IN ('signe','encaisse','annule')),
  commission_montant INTEGER NOT NULL,
  commission_reglee INTEGER NOT NULL DEFAULT 0,
  signe_le TEXT NOT NULL,
  confirme_par_freelance INTEGER NOT NULL DEFAULT 0,
  cree_le TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE checkins (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  binome_id INTEGER NOT NULL REFERENCES binomes(id),
  admin_id INTEGER NOT NULL REFERENCES users(id),
  notes TEXT NOT NULL,
  prochain_rdv TEXT,
  cree_le TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE litiges (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  binome_id INTEGER NOT NULL REFERENCES binomes(id),
  ouvert_par INTEGER NOT NULL REFERENCES users(id),
  description TEXT NOT NULL,
  statut TEXT NOT NULL DEFAULT 'ouvert' CHECK(statut IN ('ouvert','resolu','exclusion')),
  resolution TEXT,
  cree_le TEXT NOT NULL DEFAULT (datetime('now')),
  resolu_le TEXT
);

CREATE TABLE paiements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  produit TEXT NOT NULL CHECK(produit IN ('sas','academie','abonnement')),
  stripe_session_id TEXT,
  stripe_payment_intent TEXT,
  montant INTEGER NOT NULL,
  statut TEXT NOT NULL DEFAULT 'en_attente'
    CHECK(statut IN ('en_attente','paye','rembourse','echec')),
  cree_le TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE abonnements (
  user_id INTEGER PRIMARY KEY REFERENCES users(id),
  stripe_customer_id TEXT,
  stripe_subscription_id TEXT,
  statut TEXT NOT NULL DEFAULT 'inactif'
    CHECK(statut IN ('inactif','periode_gratuite','actif','impaye','annule')),
  prochaine_echeance TEXT,
  maj_le TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE evenements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  type TEXT NOT NULL,
  payload TEXT,
  cree_le TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_binomes_freelance ON binomes(freelance_id, statut);
CREATE INDEX idx_binomes_commercial ON binomes(commercial_id, statut);
CREATE INDEX idx_deals_binome ON deals(binome_id);
CREATE INDEX idx_progression_user ON progression(user_id);
