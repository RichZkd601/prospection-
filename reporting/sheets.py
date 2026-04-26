"""
Reporting Google Sheets.
Crée un nouvel onglet chaque jour avec le résumé de l'activité du bot.
Lit aussi l'onglet TARGETS pour importer les nouvelles cibles.
"""

import logging
from datetime import datetime, timezone

import gspread
from google.oauth2.service_account import Credentials

import config
import database.manager as db

log = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

STATUS_LABELS = {
    "PENDING":          "⏳ En attente",
    "CONNECTION_SENT":  "📤 Invitation envoyée",
    "CONNECTED":        "🔗 Connecté",
    "J0_SENT":          "💬 J0 envoyé",
    "J2_SENT":          "🔄 J2 relancé",
    "J7_SENT":          "🔄 J7 relancé",
    "ENGAGED":          "💡 Engagé",
    "RDV_PROPOSED":     "📅 RDV proposé",
    "CALENDLY_SENT":    "🗓 Calendly envoyé",
    "RDV_BOOKED":       "✅ RDV booké",
    "CLOSED_SOFT":      "🚪 Clôturé (doux)",
    "CLOSED_HARD":      "❌ Clôturé (ferme)",
}


def _get_client() -> gspread.Client:
    creds = Credentials.from_service_account_file(
        config.GOOGLE_SERVICE_ACCOUNT_FILE, scopes=SCOPES
    )
    return gspread.authorize(creds)


def _get_or_create_sheet(spreadsheet: gspread.Spreadsheet, title: str) -> gspread.Worksheet:
    try:
        return spreadsheet.worksheet(title)
    except gspread.WorksheetNotFound:
        return spreadsheet.add_worksheet(title=title, rows=200, cols=15)


def generate_daily_report():
    """
    Génère et écrit le rapport quotidien dans un nouvel onglet Google Sheets.
    Appeler en fin de journée (ex : 20h).
    """
    if not config.GOOGLE_SHEETS_ID:
        log.warning("GOOGLE_SHEETS_ID non configuré — rapport ignoré.")
        return

    try:
        client = _get_client()
        spreadsheet = client.open_by_key(config.GOOGLE_SHEETS_ID)
    except Exception as e:
        log.error(f"Connexion Google Sheets échouée : {e}")
        return

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sheet = _get_or_create_sheet(spreadsheet, today)
    sheet.clear()

    stats = db.get_stats(today) or {}
    prospects = db.get_all_active_prospects()

    rows = _build_report_rows(today, stats, prospects)
    if rows:
        sheet.update("A1", rows)

    # Formatage : titre en gras (ligne 1 et 3)
    _apply_formatting(sheet)

    log.info(f"Rapport quotidien écrit dans l'onglet '{today}'.")


def _build_report_rows(today: str, stats: dict, prospects: list[dict]) -> list[list]:
    rows = []

    # En-tête
    rows.append([f"📊 RAPPORT QUOTIDIEN — {today}"])
    rows.append([])

    # KPIs
    rows.append(["📈 KPIs DU JOUR", ""])
    rows.append(["Invitations envoyées",       stats.get("connections_sent", 0)])
    rows.append(["Connexions acceptées",        stats.get("connections_accepted", 0)])
    rows.append(["Messages J0 envoyés",         stats.get("j0_sent", 0)])
    rows.append(["Relances J2 envoyées",        stats.get("j2_sent", 0)])
    rows.append(["Relances J7 envoyées",        stats.get("j7_sent", 0)])
    rows.append(["Réponses IA envoyées",        stats.get("ai_responses_sent", 0)])
    rows.append(["RDV proposés",                stats.get("rdv_proposed", 0)])
    rows.append(["RDV bookés",                  stats.get("rdv_booked", 0)])
    rows.append([])

    # Taux de conversion
    convs_sent = stats.get("connections_sent", 0)
    rdv = stats.get("rdv_booked", 0)
    taux = f"{(rdv / convs_sent * 100):.1f}%" if convs_sent else "N/A"
    rows.append(["Taux de conversion (RDV / invitations)", taux])
    rows.append([])

    # Tableau des prospects actifs
    rows.append([
        "Prénom", "Nom", "Statut", "J0 envoyé", "Dernière activité",
        "Messages échangés", "URL LinkedIn",
    ])

    for p in prospects:
        history = db.get_conversation_history(p["id"])
        msg_count = len(history)
        last_activity = p.get("updated_at", "")[:10]
        j0_date = (p.get("j0_sent_at") or "")[:10]

        rows.append([
            p.get("first_name", ""),
            p.get("last_name", ""),
            STATUS_LABELS.get(p.get("status", ""), p.get("status", "")),
            j0_date,
            last_activity,
            msg_count,
            p.get("linkedin_url", ""),
        ])

    return rows


def _apply_formatting(sheet: gspread.Worksheet):
    """Applique un formatage minimal (gras sur titres)."""
    try:
        sheet.format("A1", {"textFormat": {"bold": True, "fontSize": 13}})
        sheet.format("A3", {"textFormat": {"bold": True}})
        sheet.format("A14", {"textFormat": {"bold": True}})
        # En-têtes colonnes tableau
        sheet.format("A16:G16", {
            "textFormat": {"bold": True},
            "backgroundColor": {"red": 0.22, "green": 0.46, "blue": 0.85},
        })
    except Exception as e:
        log.warning(f"Formatage Google Sheets ignoré : {e}")


# ─── Import de cibles depuis l'onglet TARGETS ─────────────────────────────────

def read_targets_from_sheet() -> list[dict]:
    """
    Lit l'onglet 'TARGETS' du Google Sheet.
    Colonnes attendues (ligne 1 = en-têtes) :
      A: linkedin_url  B: status (optionnel)
    Retourne une liste de dict {"linkedin_url": ...}.
    """
    if not config.GOOGLE_SHEETS_ID:
        log.warning("GOOGLE_SHEETS_ID non configuré — import cibles ignoré.")
        return []

    try:
        client = _get_client()
        spreadsheet = client.open_by_key(config.GOOGLE_SHEETS_ID)
        try:
            sheet = spreadsheet.worksheet("TARGETS")
        except gspread.WorksheetNotFound:
            log.warning("Onglet 'TARGETS' introuvable dans le Google Sheet.")
            return []

        records = sheet.get_all_records()
        targets = []
        for row in records:
            url = str(row.get("linkedin_url", row.get("LinkedIn URL", ""))).strip()
            if url and "linkedin.com/in/" in url:
                targets.append({"linkedin_url": url})

        log.info(f"{len(targets)} cible(s) lue(s) depuis TARGETS.")
        return targets

    except Exception as e:
        log.error(f"Lecture TARGETS échouée : {e}")
        return []


def mark_rdv_booked(linkedin_url: str):
    """
    Marque un prospect comme RDV booké dans la DB.
    Peut être appelé manuellement ou via un webhook Calendly futur.
    """
    prospect = db.get_prospect_by_url(linkedin_url)
    if prospect:
        db.update_prospect(
            prospect["id"],
            status=db.Status.RDV_BOOKED,
            rdv_booked_at=datetime.now(timezone.utc).isoformat(),
        )
        db.increment_stat("rdv_booked")
        log.info(f"RDV booké marqué pour : {linkedin_url}")
