import time
from pathlib import Path
import requests

HEADERS = {"User-Agent": "fomc-tone-event-study"}

def fetch_cached(url, cache_path):
    """Gibt das HTML von url als String zurück.

    Liegt cache_path schon vor: Datei lesen, NICHT neu laden.
    Sonst: requests.get mit User-Agent-Header und timeout,
    raise_for_status(), Ordner anlegen, Datei schreiben,
    time.sleep(1), Text zurückgeben.
    """

    cache_path = Path(cache_path)

    if cache_path.exists():
        return cache_path.read_text(encoding = "utf-8")

    response = requests.get(url, headers=HEADERS, timeout = 30)
    response.raise_for_status()
    response.encoding = "utf-8-sig" 

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(response.text, encoding = "utf-8")

    time.sleep(1)

    return cache_path.read_text(encoding = "utf-8")



def statement_links(page_html, base_url):
    """Gibt eine Liste von (datum, url) für alle Statement-Links einer Kalenderseite zurück.

    Alle <a href=...> durchgehen, href mit urljoin(base_url, href)
    absolut machen, nur behalten, was auf eines der Statement-Muster passt.
    Datum = die 8 Ziffern aus der URL (YYYYMMDD) als String.
    """ 