# CLAUDE.md — La Passerelle

Conventions pour Claude Code sur ce dépôt (copie de la section 12 du cahier des charges).

- Langue du code : anglais pour les identifiants techniques, **français pour tout texte visible par l'utilisateur** (UI, emails, erreurs) — le français des vues est fourni par Tomeo, utiliser des placeholders `{{TEXTE_...}}` explicites quand le copy définitif manque, jamais de lorem ipsum.
- Zéro framework front, zéro build step. Si une lib est envisagée, la justifier en une ligne dans la PR.
- Chaque invariant de la section 5 du cahier des charges a au moins un test qui tente de le violer.
- Migrations : jamais modifiées après coup, toujours un nouveau fichier.
- Toute somme d'argent : entiers (euros pour les deals, centimes pour Stripe), jamais de flottants.
- Toutes les dates en UTC ISO 8601 en base, affichage Europe/Paris.
- Pas de suppression physique de données métier : statuts et anonymisation.
- Commits atomiques, messages en français, préfixe de phase (`P1:`, `P2:`...).
- `npm test` doit passer avant toute fin de session de travail.

## État du projet

Voir le cahier des charges complet pour le détail des phases. Phase 0 (Socle) réalisée :
config, migrations, auth complète (inscription par rôle, connexion, déconnexion, reset mot
de passe), layouts EJS, design system, middleware rôles, journal d'événements, seed admin.

Prochaine étape : Phase 1 — Formations et paiements (Stripe, codes d'invitation, gating).
