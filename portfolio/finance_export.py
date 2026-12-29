"""Profile-scoped financial analysis workbook, without securities holdings."""
from datetime import date,timedelta
from decimal import Decimal
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from . import accounts, schedule, envelopes, journal

def export(db,owner,form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    settings=schedule.cycle_settings(db,owner)
    mode=form.get("export_mode")
    if mode=="cycles":
        first=date.fromisoformat(form["cycle_from"]+"-01").isoformat()[:7]
        last=date.fromisoformat(form["cycle_to"]+"-01").isoformat()[:7]
        start=schedule.cycle_bounds(first,settings)[0]
        end=schedule.cycle_bounds(last,settings)[1]-timedelta(days=1)
    elif mode=="dates":
        start=date.fromisoformat(form["date_from"])
        end=date.fromisoformat(form["date_to"])
        first=schedule.cycle_month(start,settings)
        last=schedule.cycle_month(end,settings)
    else:
        raise ValueError("Mode d’export invalide.")
    if end<start or first>last or (end-start).days>3660:
        raise ValueError("Sélectionnez une période valide de dix ans maximum.")
    lo,hi=start.isoformat(),end.isoformat()
    wb=Workbook()
    wb.remove(wb.active)
    def sheet(name,headers):
        ws=wb.create_sheet(name)
        ws.append(headers)
        return ws
    def add(ws,*values):
        ws.append([float(v) if isinstance(v,Decimal) else v for v in values])
        for cell in ws[ws.max_row]:
            if isinstance(cell.value,str):
                cell.data_type="s"
            elif isinstance(cell.value,float):
                cell.number_format='#,##0.00;[Red]-#,##0.00'
    info=sheet("Guide",["Champ","Valeur"])
    for k,v in [
        ("Version","1"),("Début inclus",lo),("Fin incluse",hi),("Exporté le",date.today().isoformat()),
        ("Périmètre","Profil actif ; comptes manuels, hors positions boursières"),
        ("Opérations","Flux bancaires signés ; les virements internes ne sont pas des dépenses de consommation."),
        ("Déclarations","Dépenses déclarées non rapprochées : ne pas additionner aveuglément aux opérations bancaires."),
        ("Échéances","Prévisions et confirmations ; les identifiants bancaires rapprochés renvoient à Opérations."),
        ("Remboursements","Suivi distinct ; un mouvement peut déjà être inclus dans un solde ou un relevé."),
        ("Comptes","Photographie actuelle, pas un solde historique à la fin de la période."),
        ("Cycles et enveloppes","Cycles complets intersectant la période, même si les dates personnalisées n’en couvrent qu’une partie."),
        ("Devises","Ne jamais additionner des devises différentes sans conversion."),
        ("Qualité","Données déclaratives et imports disponibles ; exhaustivité non garantie."),
        ("Confidentialité","Contient des données financières personnelles ; vérifier avant partage.")]:
        add(info,k,v)
    acc=sheet("Comptes",["ID compte","Nom","Établissement","Type","Devise","Archivé","Date référence","Solde référence","Solde calculé actuel","Solde estimé actuel","Part personnelle %","Début suivi"])
    marks=sheet("Historique soldes",["ID compte","Date","Solde de référence","Part personnelle %","Taux indicatif %"])
    debts=sheet("Dettes et créances",["ID","Nom","Type","Devise","Restant actuel","Date référence","ID échéance associée","Archivé"])
    for a in accounts.overview(db,owner)["rows"]:
        if a["kind"] in accounts.NON_CASH:
            add(debts,a["id"],a["name"],a["kind"],a["currency"],a["balance"],a["latest"]["valued"],a["credit_schedule"],bool(a["archived"]))
        else:
            add(acc,a["id"],a["name"],a["bank"],a["kind"],a["currency"],bool(a["archived"]),a["latest"]["valued"],Decimal(a["latest"]["balance"]),a["balance"],a["estimated_balance"],Decimal(a["latest"]["share"]),a["tracking_start"])
        for mark in a["history"]:
            if lo<=mark["valued"]<=hi:
                add(marks,a["id"],mark["valued"],Decimal(mark["balance"]),Decimal(mark["share"]),Decimal(mark["rate"]) if mark["rate"] else None)
    ops=sheet("Opérations",["ID opération","Date","ID compte","Compte","Devise","Montant signé","Libellé","Nature","Catégorie budget","ID enveloppe","ID lot","ID déclaration liée","ID échéance liée","ID virement partenaire"])
    cats={r["id"]:r["name"] for r in journal.expense_categories(db,owner)}
    for r in journal.entries(db,owner," AND e.booked>=? AND e.booked<=? ORDER BY e.booked,e.id",(lo,hi)):
        declared=db.execute("SELECT id,envelope FROM declared_expense WHERE entry=?",(r["id"],)).fetchone()
        assigned=db.execute("SELECT envelope FROM bank_envelope_assignment WHERE entry=?",(r["id"],)).fetchone()
        linked_envelope=declared["envelope"] if declared else assigned["envelope"] if assigned else None
        linked=db.execute("SELECT item FROM paid WHERE entry=? UNION SELECT item FROM partial_payment WHERE entry=?",(r["id"],r["id"])).fetchone()
        add(ops,r["id"],r["booked"],r["account"],r["name"],r["currency"],Decimal(r["amount"]),r["label"],r["category"],cats.get(r["expense_category"]),linked_envelope,r["batch"],declared[0] if declared else None,linked[0] if linked else None,r["category"].split("#",1)[1] if r["category"].startswith("Interne #") else None)
    dec=sheet("Déclarations",["ID","Date","ID enveloppe","ID compte","Devise","Montant dépense","Libellé","ID opération liée","Déjà inclus dans solde"])
    for r in db.execute("""SELECT d.*,x.account,a.currency FROM declared_expense d JOIN manual_account a ON a.id=d.account WHERE a.owner=? AND d.booked BETWEEN ? AND ? ORDER BY d.booked""",(owner,lo,hi)):
        add(dec,r["id"],r["booked"],r["envelope"],r["account"],r["currency"],Decimal(r["amount"]),r["label"],r["entry"],bool(r["included_in_balance"]))
    rep=sheet("Remboursements",["ID","Date","ID dette ou créance","Type","ID compte","Devise","Montant","Déjà inclus","ID opération liée","Commentaire"])
    for r in db.execute("""SELECT r.*,d.kind,d.currency FROM debt_repayment r JOIN manual_account d ON d.id=r.debt WHERE d.owner=? AND r.booked BETWEEN ? AND ? ORDER BY r.booked""",(owner,lo,hi)):
        add(rep,r["id"],r["booked"],r["debt"],r["kind"],r["account"],r["currency"],Decimal(r["amount"]),bool(r["included"]),r["entry"],r["note"])
    due=sheet("Échéances",["ID","Mois occurrence","Cycle","Date prévue","Date exécution","Nom","Nature","Catégorie","ID compte","ID destination","Devise","Prévu","Rapproché","Restant","Confirmé","Actif","Variable","IDs opérations liées","ID enveloppe remboursement"])
    env=sheet("Enveloppes",["Cycle","Début","Fin incluse","ID enveloppe","ID compte","Catégorie","Devise","Budget","Consommé","Confirmé bancaire","Déclaré en attente","Restant","Provision","Provisionnée"])
    cyc=sheet("Cycles",["Cycle","Début","Fin incluse","Devise","Salaire prévu","Contributions prévues","Sorties prévues incl enveloppes","Enveloppes prévues","Épargne prévue","Plans épargne prévus","Virements internes prévus"])
    cash=sheet("Provisions actuelles",["ID compte","Compte","Devise","Solde estimé","À réserver","Disponible"])
    period=first
    while period<=last:
        cal=schedule.calendar_view(db,owner,period,True)
        for r in cal["lines"]:
            if lo<=r["when"]<=hi or (r["executed"] and lo<=r["executed"]<=hi):
                add(due,r["id"],r["period"],period,r["when"],r["executed"],r["name"],r["kind"],r["category"],r["account"],r["destination"],r["currency"],Decimal(r["amount"]),r["actual_total"],r["remaining"],r["confirmed"],bool(r["enabled"]),bool(r["variable"]),",".join(str(e["id"]) for e in r["linked"]),r["refund_envelope"])
        for e in envelopes.view(db,owner,period)["rows"]:
            add(env,period,cal["cycle_start"],cal["cycle_end"],e["id"],e["account"],e["category_name"],e["currency"],e["amount"],e["spent"],e["bank_spent"],e["pending"],e["remaining"],e["provision"],bool(e["reserve"]))
        for currency,t in cal["totals"].items():
            add(cyc,period,cal["cycle_start"],cal["cycle_end"],currency,t["salary"],t["contributions"],t["out"],t["envelopes"],t["savings"],t["investments"],t["transfers"])
        period=schedule.shift_month(period,1)
    current=schedule.calendar_view(db,owner,schedule.cycle_month(date.today(),settings),True)
    for a in current["treasury"]:
        add(cash,a["id"],a["name"],a["currency"],a["balance"],a["reserved"],a["available"])
    for ws in wb:
        ws.freeze_panes="A2"
        ws.auto_filter.ref=ws.dimensions
        for cell in ws[1]:
            cell.font=Font(bold=True,color="FFFFFF")
            cell.fill=PatternFill("solid",fgColor="234567")
        for col in ws.columns:
            ws.column_dimensions[get_column_letter(col[0].column)].width=min(65,max(13,max(len(str(c.value or "")) for c in col)+2))
    stream=BytesIO()
    wb.save(stream)
    return stream.getvalue()
