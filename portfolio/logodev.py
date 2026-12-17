"""Logo.dev documented server-side asset download API."""
import re
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from .api_audit import open_logged

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def valid_key(key):
    return bool(re.fullmatch(r"sk_[A-Za-z0-9_-]{1,253}",key))


def asset_url(value):
    p = urlsplit(value)
    if p.scheme != "https" or p.netloc != "img.logo.dev" or not p.path.startswith("/assets/") or p.fragment:
        raise ValueError("Adresse de téléchargement Logo.dev invalide.")
    query = [(k,v) for k,v in parse_qsl(p.query) if k not in ("size","format")]
    return urlunsplit((p.scheme,p.netloc,p.path,urlencode(query+[("size","128"),("format","png")]),""))


def fetch_logo(code,key,request_json,opener=None):
    if not valid_key(key):
        raise ValueError("Clé Logo.dev invalide.")
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",code):
        raise ValueError("ISIN invalide.")
    try:
        # No redirect on the authenticated request; never forward credentials.
        client = opener or build_opener(NoRedirect())
        import json
        with open_logged(client,Request("https://api.logo.dev/v2/brands/logo?"+urlencode({"isin":code}),
            headers={"Authorization":"Bearer "+key,"Accept":"application/json"}),timeout=20) as response:
            if response.status == 202:
                raise ValueError("Logo.dev : indexation en cours.")
            raw = response.read(256*1024+1)
            if len(raw)>256*1024:
                raise ValueError("Logo.dev : réponse trop volumineuse.")
            data = json.loads(raw).get("data") or {}
        url = asset_url(data.get("url",""))
        with open_logged(client,Request(url,headers={"Accept":"image/png"}),timeout=20) as response:
            image = response.read(512*1024+1)
        from .registry import logo_type
        media = logo_type(image)
        return image,media,"Logo.dev — droits des marques réservés","https://www.logo.dev/","ISIN exact","",""
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise ValueError(f"Logo.dev HTTP {exc.code}") from None
