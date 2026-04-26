"""
Wrapper LinkedIn — s'appuie sur linkedin-api (tomquirk).
Gère la connexion, la lecture de messages, l'envoi et les demandes de connexion.
Inclut des délais humains entre chaque action pour minimiser le risque de détection.
"""

import logging
import random
import re
import time
from datetime import datetime, timezone

from linkedin_api import Linkedin

import config

log = logging.getLogger(__name__)


def _human_delay(low: float = None, high: float = None):
    """Pause aléatoire pour simuler un comportement humain."""
    lo = low if low is not None else config.DELAY_BETWEEN_MESSAGES[0]
    hi = high if high is not None else config.DELAY_BETWEEN_MESSAGES[1]
    pause = random.uniform(lo, hi)
    log.debug(f"Pause humaine : {pause:.1f}s")
    time.sleep(pause)


def _extract_public_id(linkedin_url: str) -> str | None:
    """Extrait le public_id depuis une URL LinkedIn."""
    match = re.search(r"linkedin\.com/in/([^/?#]+)", linkedin_url)
    return match.group(1).rstrip("/") if match else None


class LinkedInClient:
    def __init__(self):
        self._api: Linkedin | None = None

    def connect(self):
        """Connexion à LinkedIn. À appeler une fois au démarrage."""
        log.info("Connexion à LinkedIn en cours…")
        self._api = Linkedin(
            config.LINKEDIN_EMAIL,
            config.LINKEDIN_PASSWORD,
            authenticate=True,
        )
        _human_delay(*config.DELAY_AFTER_LOGIN)
        log.info("Connexion LinkedIn établie.")

    def _ensure_connected(self):
        if self._api is None:
            self.connect()

    # ─── Profils ──────────────────────────────────────────────────────────────

    def get_profile(self, linkedin_url: str) -> dict | None:
        """Récupère les données du profil depuis l'URL LinkedIn."""
        self._ensure_connected()
        public_id = _extract_public_id(linkedin_url)
        if not public_id:
            log.warning(f"URL invalide : {linkedin_url}")
            return None
        try:
            profile = self._api.get_profile(public_id)
            _human_delay(2, 5)
            return profile
        except Exception as e:
            log.error(f"Erreur get_profile({public_id}) : {e}")
            return None

    @staticmethod
    def extract_profile_data(profile: dict) -> dict:
        """Extrait les champs utiles d'un profil brut."""
        first_name = profile.get("firstName", "")
        last_name = profile.get("lastName", "")
        headline = profile.get("headline", "")
        summary = profile.get("summary", "")

        # URN du profil (ex: "ACoAAA…")
        entity_urn = profile.get("entityUrn", "")
        profile_urn = entity_urn.split(":")[-1] if entity_urn else ""

        return {
            "first_name": first_name,
            "last_name": last_name,
            "headline": headline,
            "summary": summary[:500] if summary else "",
            "profile_urn": profile_urn,
        }

    # ─── Connexions ───────────────────────────────────────────────────────────

    def send_connection_request(self, linkedin_url: str, message: str = "") -> bool:
        """Envoie une invitation de connexion. Retourne True si succès."""
        self._ensure_connected()
        public_id = _extract_public_id(linkedin_url)
        if not public_id:
            return False

        profile = self.get_profile(linkedin_url)
        if not profile:
            return False

        profile_urn = profile.get("entityUrn", "").split(":")[-1]
        if not profile_urn:
            log.warning(f"URN introuvable pour {linkedin_url}")
            return False

        try:
            self._api.add_connection(profile_urn, message=message)
            _human_delay(*config.DELAY_BETWEEN_CONNECTIONS)
            log.info(f"Invitation envoyée → {public_id}")
            return True
        except Exception as e:
            log.error(f"Erreur send_connection({public_id}) : {e}")
            return False

    def get_recent_connections(self, limit: int = 100) -> list[dict]:
        """Retourne la liste des connexions récentes."""
        self._ensure_connected()
        try:
            connections = self._api.get_connections(limit=limit)
            _human_delay(2, 4)
            return connections or []
        except Exception as e:
            log.error(f"Erreur get_connections : {e}")
            return []

    # ─── Messagerie ───────────────────────────────────────────────────────────

    def get_conversations(self) -> list[dict]:
        """Retourne toutes les conversations (inbox LinkedIn)."""
        self._ensure_connected()
        try:
            convs = self._api.get_conversations()
            _human_delay(3, 6)
            return convs.get("elements", []) if isinstance(convs, dict) else []
        except Exception as e:
            log.error(f"Erreur get_conversations : {e}")
            return []

    def get_conversation_messages(self, conversation_urn_id: str) -> list[dict]:
        """Retourne les messages d'une conversation."""
        self._ensure_connected()
        try:
            conv = self._api.get_conversation(conversation_urn_id)
            _human_delay(1, 3)
            elements = conv.get("elements", []) if isinstance(conv, dict) else []
            # Tri chronologique
            return sorted(elements, key=lambda m: m.get("createdAt", 0))
        except Exception as e:
            log.error(f"Erreur get_conversation({conversation_urn_id}) : {e}")
            return []

    def send_message(self, message: str, profile_urn: str = None, conversation_urn_id: str = None) -> bool:
        """Envoie un message. Nécessite profile_urn (nouveau thread) ou conversation_urn_id."""
        self._ensure_connected()
        try:
            if conversation_urn_id:
                self._api.send_message(message, conversation_urn_id=conversation_urn_id)
            elif profile_urn:
                self._api.send_message(message, recipients=[profile_urn])
            else:
                log.error("send_message : profile_urn ou conversation_urn_id requis")
                return False
            _human_delay(*config.DELAY_BETWEEN_MESSAGES)
            log.info(f"Message envoyé (conv={conversation_urn_id or 'nouveau'})")
            return True
        except Exception as e:
            log.error(f"Erreur send_message : {e}")
            return False

    # ─── Helpers ──────────────────────────────────────────────────────────────

    @staticmethod
    def parse_new_messages(conversations: list[dict], known_urns: set[str]) -> list[dict]:
        """
        Identifie les conversations avec des messages non lus.
        Retourne une liste de {conversation_urn, profile_urn, last_message, sender_urn}.
        """
        new = []
        for conv in conversations:
            try:
                events = conv.get("events", [])
                if not events:
                    continue

                last_event = events[0]
                subtype = last_event.get("subtype", "")
                if subtype != "MEMBER_TO_MEMBER":
                    continue

                # Dernier message
                msg_body = (
                    last_event.get("eventContent", {})
                    .get("com.linkedin.voyager.messaging.event.MessageEvent", {})
                    .get("attributedBody", {})
                    .get("text", "")
                )
                if not msg_body:
                    continue

                conv_urn = conv.get("entityUrn", "").split(":")[-1]
                if not conv_urn:
                    continue

                # Identifier l'expéditeur
                from_member = last_event.get("from", {})
                sender_urn = (
                    from_member.get("com.linkedin.voyager.messaging.MessagingMember", {})
                    .get("miniProfile", {})
                    .get("entityUrn", "")
                    .split(":")[-1]
                )

                # Vérifier si c'est un message reçu (pas envoyé par nous)
                participants = conv.get("participants", [])
                our_urn = None  # sera filtré dans le caller si nécessaire

                # Un message non lu si la conversation est connue et que le dernier message vient d'eux
                new.append({
                    "conversation_urn": conv_urn,
                    "sender_urn": sender_urn,
                    "last_message": msg_body,
                    "timestamp": last_event.get("createdAt", 0),
                })
            except (KeyError, AttributeError, TypeError):
                continue
        return new

    @staticmethod
    def ms_to_iso(ms_timestamp: int) -> str:
        """Convertit un timestamp en millisecondes en ISO 8601."""
        if not ms_timestamp:
            return datetime.now(timezone.utc).isoformat()
        return datetime.fromtimestamp(ms_timestamp / 1000, tz=timezone.utc).isoformat()
