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

LABELS.update({
    "signal_buy": "Acheter",
    "signal_increase": "Renforcer",
    "signal_hold": "Conserver",
    "signal_wait": "Attendre",
    "signal_reduce": "Alléger",
    "signal_sell": "Vendre",
    "signal_insufficient": "Données insuffisantes",
    "signal_vigilance": "Vigilance élevée",
    "vigilance_low": "Faible",
    "vigilance_moderate": "Modéré",
    "vigilance_high": "Élevé",
    "vigilance_critical": "Critique",
    "vigilance_unknown": "Indéterminé",
    "section_corporate": "Entreprise et secteur",
    "section_consensus": "Consensus des analystes",
    "section_recommendation": "Recommandations individuelles",
    "section_news": "Actualités",
    "section_event": "Événements",
    "section_macro": "Macroéconomie",
    "section_research": "Analyses qualitatives importées",
    "missing": "Les données essentielles ne permettent pas de conclure.",
    "risk_or_quality": "La qualité ou les risques appellent un réexamen.",
    "entry": "Le cours atteint la zone d’achat calculée.",
    "expensive": "Le cours atteint la zone de survalorisation.",
    "outside": "Le cours reste au-dessus de la zone d’achat.",
    "quality_strong": "Le score disponible indique une qualité élevée.",
    "quality_weak": "Le score disponible indique une qualité limitée.",
    "quality_unknown": "La qualité reste indéterminée.",
    "consensus_favorable": "Les avis recensés sont majoritairement favorables.",
    "consensus_neutral": "Les avis recensés sont majoritairement neutres.",
    "consensus_unfavorable": "Les avis recensés sont majoritairement défavorables.",
    "consensus_mixed": "Les avis recensés divergent.",
    "consensus_unknown": "Le consensus exploitable est absent.",
    "review": "Une nouvelle publication ou un changement de prix peut modifier le signal.",
    "strength_quality": "Qualité intrinsèque élevée.",
    "strength_discount": "Décote selon la valorisation Meridian.",
    "strength_consensus": "Consensus favorable.",
    "risk_fragile": "Score de qualité sous le seuil de fragilité.",
    "risk_expensive": "Cours au-dessus du seuil de survalorisation.",
    "risk_exceptional": "Variation exceptionnelle du cours.",
    "risk_disagreement": "Avis fortement divergents.",
    "risk_revisions": "Les baisses d’objectifs observées dominent.",
    "risk_documented": "Risque signalé dans une observation sourcée.",
    "risk_concentration": "Concentration élevée dans le profil.",
    "checkpoint_signal": "Signal général",
    "checkpoint_personal": "Signal du profil",
    "checkpoint_vigilance": "Vigilance",
    "checkpoint_checks": "Couverture",
    "checkpoint_entry": "Prix d’achat intéressant",
    "checkpoint_price": "Cours actuel",
    "checkpoint_target": "Objectif moyen",
    "action_buy": "Étudier un achat si les hypothèses restent valides.",
    "action_increase": "Étudier un renforcement après vérification de l’exposition.",
    "action_hold": "Réexaminer après une publication ou une variation importante.",
    "action_wait": "Attendre une évolution du prix ou des données.",
    "action_reduce": "Étudier une réduction de l’exposition et son coût.",
    "action_sell": "Réexaminer la thèse et les conditions d’une sortie.",
    "action_insufficient": "Actualiser les données de cours, qualité et valorisation.",
    "favorable": "Favorable",
    "neutral": "Neutre",
    "unfavorable": "Défavorable",
    "mixed": "Contrasté",
    "strong_buy": "Achat fort",
    "strong_sell": "Vente forte",
    "hold": "Conserver",
    "verify_verified": "Vérifié",
    "verify_interpretation": "Interprétation",
    "verify_unverified": "Non vérifié",
    "relation_documented": "Cause documentée",
    "relation_plausible": "Explication plausible",
    "relation_temporal": "Corrélation temporelle",
    "relation_unknown": "Cause inconnue",
    "held": "Détenus",
    "all": "Tous",
    "quality": "Qualité",
    "opportunity": "Opportunité",
    "change": "Variation",
    "vigilance": "Vigilance"
})
