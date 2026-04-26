"""
Point d'entrée du bot LinkedIn de setting.

Utilisation :
  python main.py            → démarre le bot complet
  python main.py --setup    → initialise la DB et vérifie la config
  python main.py --report   → génère le rapport du jour immédiatement
  python main.py --import   → import manuel des cibles depuis Google Sheets
"""

import argparse
import logging
import sys

import config
import database.manager as db
import reporting.sheets as sheets
import sequences.manager as seq
from linkedin.client import LinkedInClient
from scheduler.jobs import build_scheduler

log = logging.getLogger("main")


def check_config():
    """Vérifie que les variables d'environnement critiques sont définies."""
    missing = []
    for var in ("LINKEDIN_EMAIL", "LINKEDIN_PASSWORD", "ANTHROPIC_API_KEY"):
        if not getattr(config, var):
            missing.append(var)
    if missing:
        log.error(f"Variables manquantes dans .env : {', '.join(missing)}")
        sys.exit(1)

    if config.CALENDLY_LINK == "https://calendly.com/ton-lien/15min":
        log.warning("CALENDLY_LINK non personnalisé — configure-le dans .env !")

    log.info("Configuration OK.")


def cmd_setup():
    """Initialise la base de données."""
    db.init_db()
    check_config()
    log.info("Setup terminé. Tu peux lancer : python main.py")


def cmd_report():
    """Génère le rapport Google Sheets immédiatement."""
    sheets.generate_daily_report()


def cmd_import():
    """Importe les cibles depuis Google Sheets maintenant."""
    targets = sheets.read_targets_from_sheet()
    added = seq.import_targets_from_sheet(targets)
    log.info(f"Import terminé : {added} nouvelle(s) cible(s) ajoutée(s).")


def cmd_run():
    """Démarre le bot complet."""
    check_config()
    db.init_db()

    log.info("═" * 60)
    log.info("  BOT LINKEDIN SETTING — Tomeo")
    log.info(f"  Quota connexions/jour : {config.MAX_CONNECTIONS_PER_DAY}")
    log.info(f"  Intervalle vérification : {config.CHECK_INTERVAL_MINUTES} min")
    log.info(f"  Calendly : {config.CALENDLY_LINK}")
    log.info("═" * 60)

    li = LinkedInClient()

    # Connexion LinkedIn initiale
    try:
        li.connect()
    except Exception as e:
        log.error(f"Connexion LinkedIn impossible : {e}")
        log.error("Vérifie tes identifiants dans .env et que ton compte n'est pas bloqué.")
        sys.exit(1)

    # Import initial des cibles
    targets = sheets.read_targets_from_sheet()
    if targets:
        seq.import_targets_from_sheet(targets)

    # Démarrage du scheduler
    scheduler = build_scheduler(li)
    log.info("Bot démarré. Ctrl+C pour arrêter.")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        log.info("Arrêt propre du bot.")
        scheduler.shutdown(wait=False)


def main():
    parser = argparse.ArgumentParser(description="Bot LinkedIn Setting — Tomeo")
    parser.add_argument("--setup",  action="store_true", help="Initialiser la DB et vérifier la config")
    parser.add_argument("--report", action="store_true", help="Générer le rapport Google Sheets maintenant")
    parser.add_argument("--import", dest="import_targets", action="store_true", help="Importer les cibles depuis Google Sheets")
    args = parser.parse_args()

    if args.setup:
        cmd_setup()
    elif args.report:
        cmd_report()
    elif args.import_targets:
        cmd_import()
    else:
        cmd_run()


if __name__ == "__main__":
    main()
