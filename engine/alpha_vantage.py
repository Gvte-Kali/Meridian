"""Fetch one compact daily series on demand and convert it to Meridian CSV."""
import argparse
import csv
from io import StringIO
import json
import os
import sys
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from .provider import HEADER, IDENTITY, rows

ENDPOINT = "https://www.alphavantage.co/query"
MAX_BYTES = 2 * 1024 * 1024


def normalize(payload, ticker, venue, currency):
    series = payload.get("Time Series (Daily)")
    if not isinstance(series, dict) or not series:
        if "Note" in payload or "Information" in payload:
            raise ValueError("Alpha Vantage signale une limite, un quota ou une restriction d'accès")
        raise ValueError("Série journalière absente de la réponse Alpha Vantage")
    if len(series) > 100:
        raise ValueError("Réponse Alpha Vantage plus longue que le format compact")
    fields = ("1. open", "2. high", "3. low", "4. close", "5. volume")
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(HEADER)
    try:
        for day, point in sorted(series.items()):
            writer.writerow(("alpha_vantage", ticker, venue, currency, day, *(point[key] for key in fields)))
    except (KeyError, TypeError) as exc:
        raise ValueError("Format Alpha Vantage inattendu") from exc
    output.seek(0)
    list(rows(output))
    return output.getvalue()


def fetch(key, symbol, ticker, venue, currency):
    query = urlencode({
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol,
        "outputsize": "compact",
        "apikey": key,
    })
    try:
        with urlopen(f"{ENDPOINT}?{query}", timeout=15) as response:
            data = response.read(MAX_BYTES + 1)
    except URLError as exc:
        raise ValueError("Appel Alpha Vantage indisponible ou refusé") from exc
    if len(data) > MAX_BYTES:
        raise ValueError("Réponse Alpha Vantage trop volumineuse")
    payload = json.loads(data)
    if not isinstance(payload, dict):
        raise ValueError("Format Alpha Vantage inattendu")
    return normalize(payload, ticker, venue, currency)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbol", help="Symbole tel qu'il apparaît chez Alpha Vantage")
    parser.add_argument("ticker", help="Ticker local Meridian")
    parser.add_argument("venue", help="Code MIC de la cotation")
    parser.add_argument("currency", help="Devise ISO de la cotation")
    args = parser.parse_args()
    key = os.environ.get("ALPHA_VANTAGE_API_KEY")
    if not key:
        parser.error("ALPHA_VANTAGE_API_KEY doit être défini localement")
    if not all(IDENTITY.fullmatch(value) for value in (args.symbol, args.ticker, args.venue)):
        parser.error("Symbole, ticker ou place invalide")
    try:
        sys.stdout.write(fetch(key, args.symbol, args.ticker, args.venue, args.currency))
    except (ValueError, TimeoutError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
