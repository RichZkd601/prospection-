"""
Machine à états de la séquence de setting.
Orchestre J0 → réponse IA → J2 → J7 pour chaque prospect.
"""

import logging
from datetime import datetime, timezone

import config
import database.manager as db
from ai import engine as ai
from database.manager import Status
from linkedin.client import LinkedInClient

log = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ─── Envoi de connexions ───────────────────────────────────────────────────────

def process_pending_connections(li: LinkedInClient):
    """
    Envoie des invitations aux prospects PENDING dans la limite journalière.
    La liste de cibles est lue depuis la table prospects (statut PENDING).
    """
    sent_today = db.count_connections_sent_today()
    remaining = config.MAX_CONNECTIONS_PER_DAY - sent_today

    if remaining <= 0:
        log.info("Quota journalier d'invitations atteint.")
        return

    pending = db.get_prospects_by_status(Status.PENDING)
    to_send = pending[:remaining]

    for prospect in to_send:
        success = li.send_connection_request(prospect["linkedin_url"])
        if success:
            db.update_prospect(
                prospect["id"],
                status=Status.CONNECTION_SENT,
                connection_sent_at=_now_iso(),
            )
            db.increment_stat("connections_sent")
            log.info(f"Invitation → {prospect.get('first_name', prospect['linkedin_url'])}")
        else:
            log.warning(f"Échec invitation → {prospect['linkedin_url']}")


# ─── Détection nouvelles connexions ───────────────────────────────────────────

def process_new_connections(li: LinkedInClient):
    """
    Détecte les connexions récemment acceptées et déclenche le message J0.
    Compare les connexions LinkedIn avec les profils en statut CONNECTION_SENT.
    """
    log.debug("Vérification des nouvelles connexions…")
    recent_connections = li.get_recent_connections(limit=200)

    # Index des connexions actives par URN
    connection_urns = {
        c.get("miniProfile", {}).get("entityUrn", "").split(":")[-1]
        for c in recent_connections
        if c.get("miniProfile")
    }

    sent_prospects = db.get_prospects_by_status(Status.CONNECTION_SENT)

    for prospect in sent_prospects:
        if prospect.get("profile_urn") and prospect["profile_urn"] in connection_urns:
            log.info(f"Connexion acceptée : {prospect.get('first_name', prospect['linkedin_url'])}")
            db.update_prospect(
                prospect["id"],
                status=Status.CONNECTED,
                connected_at=_now_iso(),
            )
            db.increment_stat("connections_accepted")
            _send_j0(li, prospect)


# ─── Message J0 ───────────────────────────────────────────────────────────────

def _send_j0(li: LinkedInClient, prospect: dict):
    """Génère et envoie le premier message personnalisé."""
    first_name = prospect.get("first_name", "")
    headline = prospect.get("headline", "")
    summary = prospect.get("summary", "")

    # Si profil pas encore enrichi, tenter de le récupérer
    if not headline and not summary:
        profile = li.get_profile(prospect["linkedin_url"])
        if profile:
            data = li.extract_profile_data(profile)
            db.update_prospect(prospect["id"], **data)
            first_name = data["first_name"] or first_name
            headline = data["headline"]
            summary = data["summary"]

    message = ai.generate_j0_message(first_name, headline, summary)

    success = li.send_message(
        message,
        profile_urn=prospect.get("profile_urn"),
        conversation_urn_id=prospect.get("conversation_urn"),
    )

    if success:
        db.update_prospect(
            prospect["id"],
            status=Status.J0_SENT,
            j0_sent_at=_now_iso(),
        )
        db.save_message(prospect["id"], "SENT", message)
        db.increment_stat("j0_sent")
        log.info(f"J0 envoyé → {first_name or prospect['linkedin_url']}")
    else:
        log.error(f"Échec J0 → {prospect['linkedin_url']}")


# ─── Relances J2 & J7 ─────────────────────────────────────────────────────────

def process_j2_followups(li: LinkedInClient):
    """Envoie les relances J2 aux prospects sans réponse depuis J0."""
    due = db.get_prospects_pending_j2()
    log.debug(f"{len(due)} relances J2 dues.")

    for prospect in due:
        message = ai.generate_j2_message(prospect.get("first_name", ""))
        success = li.send_message(
            message,
            profile_urn=prospect.get("profile_urn"),
            conversation_urn_id=prospect.get("conversation_urn"),
        )
        if success:
            db.update_prospect(
                prospect["id"],
                status=Status.J2_SENT,
                j2_sent_at=_now_iso(),
            )
            db.save_message(prospect["id"], "SENT", message)
            db.increment_stat("j2_sent")
            log.info(f"J2 envoyé → {prospect.get('first_name', prospect['linkedin_url'])}")


def process_j7_followups(li: LinkedInClient):
    """Envoie les dernières relances J7 puis ferme la conversation."""
    due = db.get_prospects_pending_j7()
    log.debug(f"{len(due)} relances J7 dues.")

    for prospect in due:
        message = ai.generate_j7_message(prospect.get("first_name", ""))
        success = li.send_message(
            message,
            profile_urn=prospect.get("profile_urn"),
            conversation_urn_id=prospect.get("conversation_urn"),
        )
        if success:
            db.update_prospect(
                prospect["id"],
                status=Status.J7_SENT,
                j7_sent_at=_now_iso(),
                closed_at=_now_iso(),
            )
            db.save_message(prospect["id"], "SENT", message)
            db.increment_stat("j7_sent")
            log.info(f"J7 + clôture → {prospect.get('first_name', prospect['linkedin_url'])}")


# ─── Traitement des messages entrants ─────────────────────────────────────────

def process_incoming_messages(li: LinkedInClient):
    """
    Lit l'inbox LinkedIn, identifie les messages entrants non traités
    et génère + envoie les réponses IA.
    """
    log.debug("Lecture de l'inbox…")
    conversations = li.get_conversations()

    for conv in conversations:
        try:
            _handle_conversation(li, conv)
        except Exception as e:
            log.error(f"Erreur traitement conversation : {e}", exc_info=True)


def _handle_conversation(li: LinkedInClient, conv: dict):
    """Traite une conversation individuelle."""
    # Extraire l'URN de conversation
    conv_urn_raw = conv.get("entityUrn", "")
    conv_urn = conv_urn_raw.split(":")[-1]
    if not conv_urn:
        return

    # Identifier le participant (pas nous)
    participants = conv.get("participants", [])
    sender_urn = None
    for p in participants:
        mini = (
            p.get("com.linkedin.voyager.messaging.MessagingMember", {})
            .get("miniProfile", {})
        )
        if mini:
            sender_urn = mini.get("entityUrn", "").split(":")[-1]
            break

    if not sender_urn:
        return

    # Chercher le prospect dans notre DB par URN ou conversation_urn
    prospect = db.get_prospect_by_urn(sender_urn)
    if not prospect:
        # Prospect non suivi — ignorer
        return

    # Statuts pour lesquels on ne répond plus
    inactive_statuses = {Status.CLOSED_HARD, Status.RDV_BOOKED, Status.CLOSED_SOFT}
    if prospect["status"] in inactive_statuses:
        return

    # Récupérer le dernier message de la conversation
    messages = li.get_conversation_messages(conv_urn)
    if not messages:
        return

    last = messages[-1]
    sender_in_msg = (
        last.get("from", {})
        .get("com.linkedin.voyager.messaging.MessagingMember", {})
        .get("miniProfile", {})
        .get("entityUrn", "")
        .split(":")[-1]
    )

    # Ignorer si c'est nous qui avons envoyé le dernier message
    if sender_in_msg != sender_urn:
        return

    msg_text = (
        last.get("eventContent", {})
        .get("com.linkedin.voyager.messaging.event.MessageEvent", {})
        .get("attributedBody", {})
        .get("text", "")
    )
    if not msg_text:
        return

    # Vérifier si ce message est déjà traité (éviter les doublons)
    history = db.get_conversation_history(prospect["id"])
    if history and history[-1]["direction"] == "RECEIVED" and history[-1]["content"] == msg_text:
        return  # Déjà traité

    # Enregistrer le message reçu
    msg_ts = li.ms_to_iso(last.get("createdAt", 0))
    db.save_message(prospect["id"], "RECEIVED", msg_text, sent_at=msg_ts)

    # Mettre à jour le statut et la conversation_urn si nécessaire
    update_kwargs = {"last_message_at": msg_ts}
    if not prospect.get("conversation_urn"):
        update_kwargs["conversation_urn"] = conv_urn
    if prospect["status"] in {Status.J0_SENT, Status.J2_SENT, Status.J7_SENT, Status.CONNECTED}:
        update_kwargs["status"] = Status.ENGAGED
    db.update_prospect(prospect["id"], **update_kwargs)

    # Générer la réponse IA
    ai_response = ai.analyze_and_respond(
        first_name=prospect.get("first_name", ""),
        conversation_history=db.get_conversation_history(prospect["id"]),
        new_message=msg_text,
    )

    if not ai_response.message:
        return

    # Envoyer la réponse
    success = li.send_message(
        ai_response.message,
        conversation_urn_id=conv_urn,
        profile_urn=prospect.get("profile_urn"),
    )

    if success:
        db.save_message(
            prospect["id"], "SENT", ai_response.message, intent=ai_response.intent
        )
        db.increment_stat("ai_responses_sent")

        # Mise à jour du statut selon l'action IA
        _apply_action(prospect["id"], ai_response.action)

        log.info(
            f"Réponse IA → {prospect.get('first_name', '')} "
            f"[{ai_response.intent}] [{ai_response.action}]"
        )


def _apply_action(prospect_id: int, action: str):
    """Met à jour le statut du prospect selon l'action décidée par Claude."""
    now = _now_iso()
    if action == "SEND_CALENDLY":
        db.update_prospect(
            prospect_id,
            status=Status.CALENDLY_SENT,
            calendly_sent_at=now,
        )
        db.increment_stat("rdv_proposed")
    elif action == "CLOSE_SOFT":
        db.update_prospect(
            prospect_id,
            status=Status.CLOSED_SOFT,
            closed_at=now,
        )
    elif action == "CLOSE_HARD":
        db.update_prospect(
            prospect_id,
            status=Status.CLOSED_HARD,
            closed_at=now,
        )
    # SEND_MESSAGE → statut reste ENGAGED, rien à changer


# ─── Import de cibles depuis Google Sheets ────────────────────────────────────

def import_targets_from_sheet(targets: list[dict]):
    """
    Importe des cibles depuis Google Sheets (onglet TARGETS).
    targets : liste de dict avec clé "linkedin_url" au minimum.
    """
    added = 0
    for target in targets:
        url = target.get("linkedin_url", "").strip()
        if not url:
            continue
        existing = db.get_prospect_by_url(url)
        if not existing:
            db.upsert_prospect(url, status=Status.PENDING)
            added += 1
    log.info(f"{added} nouvelle(s) cible(s) importée(s) depuis Google Sheets.")
    return added
