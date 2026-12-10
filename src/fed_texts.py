import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "fomc-tone-event-study"}

# Überschrift über jedem Sitzungsblock der Historien-Seiten,
# z. B. "January 28-29 Meeting - 2020" oder "August 10 Conference Call - 2007"
HEADING_PATTERN = re.compile(r"(Meeting|Conference Call) - \d{4}")

# Datum als 8 Ziffern (YYYYMMDD) irgendwo in der Adresse
DATE_PATTERN = re.compile(r"(\d{8})")

# Statement auf der Kalenderseite ab 2021: ...monetary20220126a.htm
# "a\.htm" verlangt den Punkt direkt hinter dem a, damit fällt die
# Implementation Note ...a1.htm heraus. Das $ verlangt zusätzlich, dass die
# Adresse dort endet (kein Anhang wie #top).
CALENDAR_STATEMENT_PATTERN = re.compile(r"monetary(\d{8})a\.htm$")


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


def historical_statement_links(page_html, page_url):
    """Sammelt die Statement-Links einer Historien-Seite (fomchistorical{YYYY}.htm, 1999-2020).

    Filter: Linktext ist genau "Statement".
    Rückgabe: Liste mit einem Dictionary je Link:
        date     8 Ziffern aus der Adresse (YYYYMMDD) als String
        url      absolute Adresse (urljoin, weil die Seite relative Pfade enthält)
        heading  Überschrift, die im HTML VOR dem Link steht. Achtung: Das ist eine
                 Zuordnung nach Position, nicht nach Inhalt (20191011 steht unter
                 der September-Sitzung, kam aber drei Wochen später).
        source   "historical"
    """
    soup = BeautifulSoup(page_html, "html.parser")
    links = soup.find_all("a", href=True)

    rows = []

    for link in links:
        text = link.get_text(strip=True)

        if text == "Statement":
            full_url = urljoin(page_url, link["href"])
            date_match = DATE_PATTERN.search(full_url)

            if date_match:
                heading = link.find_previous(string=HEADING_PATTERN)

                if heading is None:
                    heading_text = ""
                else:
                    heading_text = heading.strip()

                row = {
                    "date": date_match.group(1),
                    "url": full_url,
                    "heading": heading_text,
                    "source": "historical",
                }
                rows.append(row)

    return rows


def calendar_statement_links(page_html, page_url):
    """Sammelt die Statement-Links der Kalenderseite (fomccalendars.htm, ab 2021).

    Der Linktext ist dort nur "HTML", deshalb Filter über die Adresse
    (CALENDAR_STATEMENT_PATTERN). Die Überschrift wird hier nicht ausgelesen,
    heading bleibt leer.
    Rückgabe wie bei historical_statement_links, mit source = "calendar".
    """
    soup = BeautifulSoup(page_html, "html.parser")
    links = soup.find_all("a", href=True)

    rows = []

    for link in links:
        match = CALENDAR_STATEMENT_PATTERN.search(link["href"])

        if match:
            row = {
                "date": match.group(1),
                "url": urljoin(page_url, link["href"]),
                "heading": "",
                "source": "calendar",
            }
            rows.append(row)

    return rows
