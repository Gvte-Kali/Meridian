"""Conservative EUR reference resolution and licensed local logos."""
import re
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

# Reference venues, not a claim about the broker's execution venue.
VENUES = ("XETR", "XPAR", "XAMS", "XBRU", "XMIL", "XMAD", "XFRA", "XGAT", "XSTU", "XDUS", "XMUN", "XHAM", "XLSX")
AGENT = "Meridian/1.0 (https://github.com/Gvte-Kali/Meridian)"


def choose(rows):
    pairs = {(r.get("ticker"), r.get("name")) for r in rows if r.get("ticker") and r.get("name")}
    tickers = {t for t, _ in pairs}
    if len(tickers) != 1:
        return None
    return next(iter(tickers)), sorted(n for _, n in pairs)[0]


def resolve_batch(codes, key, request_json, wait=None):
    """Keep successful matches even when another market or instrument fails."""
    from .registry import STOP
    wait = wait or STOP.wait
    remaining = list(codes)
    resolved, errors = {}, []
    for mic in VENUES:
        if not remaining or STOP.is_set():
            break
        try:
            result = request_json("https://api.openfigi.com/v3/mapping",
                [{"idType":"ID_ISIN","idValue":code,"currency":"EUR","micCode":mic} for code in remaining],
                {"X-OPENFIGI-APIKEY":key} if key else {})
        except ValueError as exc:
            detail = str(exc)
            # request_json emits sanitized messages only; never log raw provider bodies.
            errors.append(f"{mic}: {detail}" if detail.startswith(("Fournisseur HTTP ", "Fournisseur inaccessible")) else f"{mic}: réponse invalide")
            # Authentication, rate limits and connection failures must not trigger more requests.
            if detail.startswith("Fournisseur"):
                break
        else:
            if not isinstance(result,list) or len(result)!=len(remaining):
                errors.append(f"{mic}: réponse de lot invalide")
            else:
                for code, item in zip(remaining,result):
                    if not isinstance(item,dict) or "error" in item:
                        errors.append(f"{mic}/{code}: résultat individuel refusé")
                        continue
                    rows = item.get("data")
                    if rows is None and "warning" in item:
                        continue
                    if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows):
                        errors.append(f"{mic}/{code}: format invalide")
                        continue
                    selected = choose(rows)
                    if selected:
                        resolved[code] = (selected[0],mic,selected[1])
                remaining = [c for c in remaining if c not in resolved]
        if wait(3.1):
            break
    return resolved, errors


# Match issuers only through recognizable fund-brand prefixes, not ticker guesses.
# These are lookup aliases, not a portfolio-specific instrument list.
ISSUERS = (
    (("ishares", "ishrs", "ish div", "ish "), "iShares"),
    (("amundi", "am pea", "am msci", "amundi pea"), "Amundi"),
    (("bnp paribas", "bnp pa", "bnp easy"), "BNP Paribas"),
    (("vanguard",), "Vanguard"),
    (("spdr",), "SPDR"),
    (("xtrackers",), "Xtrackers"),
    (("invesco",), "Invesco"),
    (("lyxor",), "Lyxor"),
)


def normalized(value):
    import unicodedata
    value = unicodedata.normalize("NFKD",value).encode("ascii","ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+",value))


def issuer_name(name):
    value = normalized(name)
    for prefixes, issuer in ISSUERS:
        if any(value == p.strip() or value.startswith(p.strip()+" ") for p in prefixes):
            return issuer
    return ""


def exact_entity(name, entity):
    """Require a normalized exact label/alias; never accept search rank alone."""
    labels = [v.get("value","") for v in entity.get("labels",{}).values()]
    labels += [v.get("value","") for values in entity.get("aliases",{}).values() for v in values]
    return normalized(name) in {normalized(v) for v in labels}


def wikidata_entity(name, request_json):
    headers = {"User-Agent": AGENT}
    base = "https://www.wikidata.org/w/api.php?"
    data = request_json(base+urlencode({"action":"wbsearchentities","search":name,"language":"en","format":"json","limit":5}),headers=headers)
    ids = [r["id"] for r in data.get("search",[]) if re.fullmatch(r"Q[0-9]+",r.get("id",""))]
    if not ids:
        return None
    data = request_json(base+urlencode({"action":"wbgetentities","ids":"|".join(ids),"props":"labels|aliases|claims","languages":"en|fr","format":"json"}),headers=headers)
    matches = [v for v in data.get("entities",{}).values() if exact_entity(name,v)]
    return matches[0] if len(matches)==1 else None


def claim_values(entity, prop):
    return [c.get("mainsnak",{}).get("datavalue",{}).get("value") for c in entity.get("claims",{}).get(prop,[]) if c.get("rank")!="deprecated"]


def logo_filename(code, name, request_json, fund=False):
    headers = {"User-Agent": AGENT}
    query = 'SELECT DISTINCT ?logo WHERE { ?item wdt:P946 "' + code + '" ; wdt:P154 ?logo . } LIMIT 2'
    data = request_json("https://query.wikidata.org/sparql?"+urlencode({"query":query,"format":"json"}),headers=headers)
    rows = data.get("results",{}).get("bindings",[])
    if len(rows)==1:
        from urllib.parse import unquote
        return unquote(urlparse(rows[0]["logo"]["value"]).path.rsplit("/",1)[-1]),"ISIN"
    issuer = issuer_name(name) if fund else ""
    target = issuer or name
    # Strip legal suffixes only for search, then still require exact alias
    # match and independently verified ISIN for ordinary shares.
    entity = wikidata_entity(target, request_json) if target else None
    if not entity:
        return None
    if not issuer and code not in claim_values(entity,"P946"):
        return None
    files = {v for v in claim_values(entity,"P154") if isinstance(v,str)}
    if len(files)!=1:
        return None
    return next(iter(files)), "Émetteur : "+issuer if issuer else "ISIN"


def commons_logo(code, request_json, name="", fund=False):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",code):
        return None
    selected = logo_filename(code,name,request_json,fund)
    if not selected:
        return None
    filename, association = selected
    headers = {"User-Agent": AGENT}
    info = request_json("https://commons.wikimedia.org/w/api.php?"+urlencode({
        "action":"query","format":"json","prop":"imageinfo","titles":"File:"+filename,
        "iiprop":"url|mime|extmetadata","iiurlwidth":128}),headers=headers)
    pages = list(info.get("query",{}).get("pages",{}).values())
    if len(pages)!=1 or not pages[0].get("imageinfo"):
        return None
    image = pages[0]["imageinfo"][0]
    meta = image.get("extmetadata",{})
    license = meta.get("LicenseShortName",{}).get("value","")
    # Attribution-required licenses are not used automatically until we
    # have a complete attribution and redistribution workflow.
    if license not in ("Public domain","CC0","CC0 1.0"):
        return None
    url = image.get("thumburl") or image.get("url","")
    parsed = urlparse(url)
    if parsed.scheme!="https" or parsed.hostname!="upload.wikimedia.org":
        return None
    with urlopen(Request(url,headers=headers),timeout=15) as response:
        final = urlparse(response.geturl())
        if final.scheme!="https" or final.hostname!="upload.wikimedia.org":
            return None
        raw = response.read(512*1024+1)
    from .registry import logo_type
    media = logo_type(raw)
    from urllib.parse import quote
    return raw,media,license,"https://commons.wikimedia.org/wiki/File:"+quote(filename.replace(" ","_"),safe=""),association
