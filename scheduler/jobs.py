"""
Planificateur APScheduler — définit quand chaque tâche s'exécute.

Horaires :
  09:00  → import des nouvelles cibles (Google Sheets TARGETS)
  09:05  → envoi des invitations (20 max)
  Toutes les 5 min → vérification nouvelles connexions + inbox + relances dues
  20:00  → génération du rapport Google Sheets quotidien
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

import config
import database.manager as db
import reporting.sheets as sheets
import sequences.manager as seq
from linkedin.client import LinkedInClient

log = logging.getLogger(__name__)


def _safe(fn_name: str, fn, *args, **kwargs):
    """Wrapper pour qu'une tâche en erreur n'arrête pas le scheduler."""
    try:
        fn(*args, **kwargs)
    except Exception as e:
        log.error(f"[JOB ERREUR] {fn_name} : {e}", exc_info=True)


def build_scheduler(li: LinkedInClient) -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="Europe/Paris")

    # ── Import cibles Google Sheets → DB ──────────────────────────────────────
    def job_import_targets():
        log.info("JOB : import des cibles…")
        targets = sheets.read_targets_from_sheet()
        if targets:
            seq.import_targets_from_sheet(targets)

    scheduler.add_job(
        lambda: _safe("import_targets", job_import_targets),
        CronTrigger(hour=9, minute=0),
        id="import_targets",
        name="Import cibles Google Sheets",
        replace_existing=True,
    )

    # ── Envoi des invitations de connexion ────────────────────────────────────
    def job_send_connections():
        log.info("JOB : envoi invitations…")
        seq.process_pending_connections(li)

    scheduler.add_job(
        lambda: _safe("send_connections", job_send_connections),
        CronTrigger(hour=9, minute=5),
        id="send_connections",
        name="Envoi invitations LinkedIn",
        replace_existing=True,
    )

    # ── Boucle principale : check connexions + inbox + relances ───────────────
    def job_main_loop():
        log.debug("JOB : boucle principale…")
        seq.process_new_connections(li)
        seq.process_incoming_messages(li)
        seq.process_j2_followups(li)
        seq.process_j7_followups(li)

    scheduler.add_job(
        lambda: _safe("main_loop", job_main_loop),
        IntervalTrigger(minutes=config.CHECK_INTERVAL_MINUTES),
        id="main_loop",
        name=f"Boucle principale (/{config.CHECK_INTERVAL_MINUTES}min)",
        replace_existing=True,
    )

    # ── Rapport quotidien Google Sheets ───────────────────────────────────────
    def job_daily_report():
        log.info("JOB : génération rapport quotidien…")
        sheets.generate_daily_report()

    scheduler.add_job(
        lambda: _safe("daily_report", job_daily_report),
        CronTrigger(hour=20, minute=0),
        id="daily_report",
        name="Rapport quotidien Google Sheets",
        replace_existing=True,
    )

    return scheduler
