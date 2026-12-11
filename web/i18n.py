"""Meridian's browser-facing translations, independent of stored data and CSV schemas."""
import json
from pathlib import Path
import re

DEFAULT_LANGUAGE = "en"
LANGUAGES = {"en": "English", "fr": "Français"}
ENGLISH = json.loads((Path(__file__).parent / "locales" / "en.json").read_text(encoding="utf-8"))

FRENCH = json.loads((Path(__file__).parent / "locales" / "fr.json").read_text(encoding="utf-8"))
FIELD_ERROR = re.compile(r"([a-z_]+): (required|invalid decimal|out of range|invalid date)")

# Existing Engine versions return human-readable errors and activity messages.
# Preserve their parameters without translating user-entered names or identifiers.
MESSAGES = (
    (r"Champ invalide : (.+)\.", "Invalid field: {}."),
    (r"Renseignez le champ (.+)\.", "Enter a value for {}."),
    (r"Cotation absente de la watchlist, ligne (\d+)\.", "Listing not found in the watchlist, row {}."),
    (r"Ligne CSV invalide ou dupliquée \((\d+)\)", "Invalid or duplicate CSV row ({})."),
    (r"(.+) doit être un nombre entre (.+) et (.+)", "{} must be a number between {} and {}."),
    (r"Seuils identiques pour (.+)", "Thresholds for {} must differ."),
    (r"(\d+) lignes modifiées sur (\d+)", "{} of {} rows updated"),
    (r"(.+) · (\d+) lignes modifiées", "{} · {} rows updated"),
    (r"(.+) · requête ou import refusé", "{} · request or import refused"),
)


def translate(language, message):
    if language == "en":
        if message in ENGLISH:
            return ENGLISH[message]
        for pattern, translated in MESSAGES:
            match = re.fullmatch(pattern, message)
            if match:
                return translated.format(*match.groups())
    return FRENCH.get(message,message) if language == "fr" else message


def browser_error(language, message):
    message = str(message)
    match = FIELD_ERROR.fullmatch(message)
    if match:
        name, reason = match.groups()
        if language == "fr":
            reason = {"required":"champ obligatoire","invalid decimal":"nombre invalide",
                      "out of range":"valeur hors limites","invalid date":"date invalide"}[reason]
        return f"{name}: {reason}"
    if message in FRENCH:
        return translate(language,message)
    translated = translate(language, message)
    if language == "en" and (translated != message or message in ENGLISH):
        return translated
    if language == "fr" and (message in ENGLISH or any(re.fullmatch(pattern, message) for pattern, _ in MESSAGES)):
        return message
    # Framework and parser exceptions may contain unlocalized implementation details.
    return translate(language, "Données invalides.")


LABELS = {
    "cto":"CTO", "pea":"PEA sans retrait", "pea_withdrawal":"Retrait PEA",
    "manual":"Achat manuel", "scheduled":"Achat programmé",
    "opening": "Position initiale", "buy": "Achat", "sell": "Vente", "dividend": "Dividende",
    "action": "Action", "etf": "ETF", "obligation": "Obligation", "autre": "Autre",
    "success": "Réussi", "error": "Échec", "running": "En cours", "waiting": "En attente",
    "canceled": "Interrompu", "crashed": "Échec", "new": "En attente", "unknown": "Inconnu",
    "profitability": "Rentabilité", "growth": "Croissance", "balance_sheet": "Bilan",
    "valuation": "Valorisation", "momentum": "Momentum", "resilience": "Résilience",
    "revenue_growth": "Croissance du chiffre d’affaires", "operating_margin": "Marge opérationnelle",
    "net_margin": "Marge nette", "roe": "ROE", "roic": "ROIC",
    "net_debt_to_ebitda": "Dette nette / EBITDA", "free_cash_flow": "Flux de trésorerie disponible",
    "value": "Valeur MACD", "signal": "Signal MACD", "lower": "Bande basse",
    "middle": "Bande centrale", "upper": "Bande haute", "support": "Support", "resistance": "Résistance",
    "meridian": "Application Meridian", "market": "Données de marché", "watchlist": "Watchlist",
    "portfolios": "Portefeuilles et Trade Republic",
    "web_admin": "Compte administrateur", "instrument": "Instruments", "daily_price": "Cours quotidiens",
    "portfolio": "Portefeuilles", "operation": "Opérations", "model_snapshot": "Analyses enregistrées",
    "report_archive": "Archives des rapports", "activity": "Activité", "tr_batch": "Lots Trade Republic",
    "tr_event": "Opérations Trade Republic", "tr_batch_row": "Lignes d’import Trade Republic",
}
