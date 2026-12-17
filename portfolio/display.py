"""French display labels; raw broker codes remain immutable."""
LABELS = {
    "BUY": "Achat de titres", "SELL": "Vente de titres",
    "CUSTOMER_INPAYMENT": "Dépôt d’argent",
    "TRANSFER_IN": "Virement entrant", "TRANSFER_OUT": "Virement sortant",
    "TRANSFER_INSTANT_INBOUND": "Virement instantané entrant",
    "TRANSFER_INSTANT_OUTBOUND": "Virement instantané sortant",
    "REFERRAL": "Prime de parrainage", "PEA_MARKETING": "Prime PEA",
    "CARD_ORDERING_FEE": "Frais de commande de carte",
    "CARD_TRANSACTION": "Paiement par carte",
}

def transaction_label(code):
    return LABELS.get(code, code)

LABELS.update({
    "CUSTOMER_INBOUND": "Dépôt",
    "TRANSFER_DIRECT_DEBIT_INBOUND": "Virement par prélèvement",
    "DIVIDEND": "Dividende", "DISTRIBUTION": "Distribution",
    "INTEREST_PAYMENT": "Intérêts", "BENEFITS_SAVEBACK": "Prime Saveback",
    "CARD_TRANSACTION_INTERNATIONAL": "Paiement international",
    "TAX_OPTIMIZATION": "Régularisation fiscale",
})
