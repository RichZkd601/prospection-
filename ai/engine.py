"""
Moteur IA — utilise Claude pour analyser les messages entrants et générer les réponses.
Prompt caching activé sur le system prompt (long + stable = économies significatives).
"""

import json
import logging
import random
import re
from dataclasses import dataclass

import anthropic

import config
from ai.prompts import (
    SYSTEM_PROMPT,
    J0_TEMPLATES,
    J2_TEMPLATE,
    J7_TEMPLATE,
    CALENDLY_SUFFIX,
    PERSONALIZATION_PROMPT,
)

log = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 512


@dataclass
class AIResponse:
    intent: str
    action: str
    message: str
    reasoning: str


def _call_claude(messages: list[dict], system: list[dict] | None = None) -> str:
    """Appel brut à l'API Claude avec retry simple."""
    kwargs = dict(model=MODEL, max_tokens=MAX_TOKENS, messages=messages)
    if system:
        kwargs["system"] = system
    response = _client.messages.create(**kwargs)
    return response.content[0].text.strip()


def _parse_ai_response(raw: str) -> AIResponse:
    """Parse le JSON retourné par Claude. Fallback si JSON invalide."""
    try:
        # Extraire le JSON même si Claude a ajouté du texte autour
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            data = json.loads(match.group())
            return AIResponse(
                intent=data.get("intent", "NEUTRAL"),
                action=data.get("action", "SEND_MESSAGE"),
                message=data.get("message", ""),
                reasoning=data.get("reasoning", ""),
            )
    except (json.JSONDecodeError, KeyError):
        pass
    # Fallback : continuer la conversation sans action spéciale
    log.warning("Réponse Claude non parseable, utilisation du fallback.")
    return AIResponse(
        intent="NEUTRAL",
        action="SEND_MESSAGE",
        message="Je comprends ! Dis-moi, comment se passe ton activité en ce moment ?",
        reasoning="Fallback — JSON invalide reçu de Claude",
    )


def generate_j0_message(first_name: str, headline: str, summary: str) -> str:
    """Génère le premier message personnalisé J0."""
    personalization = _generate_personalization(headline, summary)
    template = random.choice(J0_TEMPLATES)
    return template.format(first_name=first_name, personalization=personalization)


def _generate_personalization(headline: str, summary: str) -> str:
    """Génère une phrase de personnalisation courte à partir du profil."""
    if not headline and not summary:
        return "j'adore les profils comme le tien."

    prompt = PERSONALIZATION_PROMPT.format(
        headline=headline or "(non renseigné)",
        summary=(summary or "")[:300],
    )
    try:
        result = _call_claude(
            messages=[{"role": "user", "content": prompt}]
        )
        # Nettoyer la réponse (enlever guillemets résiduels)
        return result.strip('" \n.')  + "."
    except Exception as e:
        log.warning(f"Personnalisation échouée : {e}")
        return "j'ai adoré jeter un œil à ton parcours."


def generate_j2_message(first_name: str) -> str:
    return J2_TEMPLATE.format(first_name=first_name)


def generate_j7_message(first_name: str) -> str:
    return J7_TEMPLATE.format(first_name=first_name)


def analyze_and_respond(
    first_name: str,
    conversation_history: list[dict],
    new_message: str,
) -> AIResponse:
    """
    Analyse le message entrant et génère la réponse appropriée.
    conversation_history : liste de dict {"direction": "SENT"|"RECEIVED", "content": str}
    """
    # Construction du contexte de conversation pour Claude
    chat_messages = []

    for msg in conversation_history:
        role = "assistant" if msg["direction"] == "SENT" else "user"
        chat_messages.append({"role": role, "content": msg["content"]})

    # Ajouter le nouveau message entrant
    chat_messages.append({"role": "user", "content": new_message})

    # System prompt avec cache_control (économise 90 % du coût sur les tokens système)
    system = [
        {
            "type": "text",
            "text": SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        }
    ]

    # Instruction finale pour forcer le JSON
    chat_messages.append({
        "role": "user",
        "content": (
            f"[CONTEXTE INTERNE — ne pas mentionner dans le message] "
            f"Le prospect s'appelle {first_name}. "
            "Analyse son dernier message et génère ta réponse optimale en JSON uniquement."
        ),
    })

    try:
        raw = _call_claude(messages=chat_messages, system=system)
        response = _parse_ai_response(raw)

        # Si action = SEND_CALENDLY, s'assurer que le lien est dans le message
        if response.action == "SEND_CALENDLY" and config.CALENDLY_LINK not in response.message:
            response.message += CALENDLY_SUFFIX

        log.info(f"[AI] {first_name} — intent={response.intent} action={response.action}")
        return response

    except anthropic.APIError as e:
        log.error(f"Erreur API Claude : {e}")
        return AIResponse(
            intent="NEUTRAL",
            action="SEND_MESSAGE",
            message="Désolé, je reviens vers toi rapidement !",
            reasoning="Erreur API",
        )
