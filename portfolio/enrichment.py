"""Conservative EUR reference resolution and licensed local logos."""
import re
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

# Reference venues, not a claim about the broker's execution venue.
VENUES = ("XETR", "XPAR", "XAMS", "XBRU", "XMIL", "XMAD")
AGENT = "Meridian/1.0 (https://github.com/Gvte-Kali/Meridian)"


def choose(rows):
    pairs = {(r.get("ticker"), r.get("name")) for r in rows if r.get("ticker") and r.get("name")}
    tickers = {t for t, _ in pairs}
    if len(tickers) != 1:
        return None
    return next(iter(tickers)), sorted(n for _, n in pairs)[0]


def resolve_batch(codes, key, request_json):
    remaining = list(codes)
    resolved = {}
    for mic in VENUES:
        if not remaining:
            break
        result = request_json("https://api.openfigi.com/v3/mapping",
            [{"idType":"ID_ISIN","idValue":code,"currency":"EUR","micCode":mic} for code in remaining],
            {"X-OPENFIGI-APIKEY":key} if key else {})
        if not isinstance(result,list) or len(result)!=len(remaining):
            raise ValueError("Réponse OpenFIGI EUR invalide.")
        for code, item in zip(remaining,result):
            if not isinstance(item,dict) or "error" in item:
                raise ValueError("Recherche EUR refusée.")
            selected = choose(item.get("data") or [])
            if selected:
                resolved[code] = (selected[0],mic,selected[1])
        remaining = [c for c in remaining if c not in resolved]
        # At most 20 requests/minute, regardless of optional key.
        from .registry import STOP
        if STOP.wait(3.1):
            break
    return resolved


def commons_logo(code, request_json):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",code):
        return None
    headers = {"User-Agent": AGENT}
    query = 'SELECT DISTINCT ?logo WHERE { ?item wdt:P946 "' + code + '" ; wdt:P154 ?logo . } LIMIT 2'
    data = request_json("https://query.wikidata.org/sparql?"+urlencode({"query":query,"format":"json"}),headers=headers)
    rows = data.get("results",{}).get("bindings",[])
    if len(rows)!=1:
        return None
    from urllib.parse import unquote
    filename = unquote(urlparse(rows[0]["logo"]["value"]).path.rsplit("/",1)[-1])
    info = request_json("https://commons.wikimedia.org/w/api.php?"+urlencode({
        "action":"query","format":"json","prop":"imageinfo","titles":"File:"+filename,
        "iiprop":"url|mime|extmetadata","iiurlwidth":128}),headers=headers)
    pages = list(info.get("query",{}).get("pages",{}).values())
    if len(pages)!=1 or not pages[0].get("imageinfo"):
        return None
    image = pages[0]["imageinfo"][0]
    meta = image.get("extmetadata",{})
    license = meta.get("LicenseShortName",{}).get("value","")
    # Only public-domain / CC0 assets for automatic use; other licenses
    # require a separate attribution workflow.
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
    return raw,media,license,"https://commons.wikimedia.org/wiki/File:"+filename.replace(" ","_")
