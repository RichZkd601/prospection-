# La Passerelle

Plateforme de mise en relation entre freelances digitaux et commerciaux indépendants
(apporteurs d'affaires). Voir le cahier des charges complet fourni par Tomeo pour la
vision produit, le modèle de données et le plan de réalisation par phases.

## Stack

Node.js 20+, Express 4, SQLite (`better-sqlite3`), EJS, sessions SQLite, Stripe, Resend.
Aucun framework front, aucun build step.

## Démarrage

```bash
cp .env.example .env
# renseigner au minimum SESSION_SECRET, ADMIN_EMAIL, ADMIN_PASSWORD
npm install
npm run migrate
npm run seed     # crée le compte admin
npm run dev
```

L'application écoute par défaut sur `http://localhost:3000`.

## Tests

```bash
npm test
```

## État d'avancement

- **Phase 0 — Socle** : fait. Auth complète (inscription par rôle, connexion,
  déconnexion, réinitialisation de mot de passe), layouts, design system,
  middleware de rôles, journal d'événements, seed admin.
- Phases 1 à 4 : à venir (formations & paiements Stripe, profils & annuaires,
  binômes & deals, abonnement & finitions). Voir le cahier des charges.

## Déploiement

Prévu sur Railway avec volume persistant pour le fichier SQLite et le dossier
`uploads/`. Variables d'environnement décrites dans `.env.example`.
