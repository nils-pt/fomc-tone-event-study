"""Sammelt alle FOMC-Statement-Adressen und lädt jedes Statement einmal in den Cache.

Aufruf (Env fomc, Startordner egal):
    python scripts/download_statements.py

Ablauf:
1) Historien-Seiten 1999-2020 und die Kalenderseite (ab 2021) laden
2) Statement-Links einsammeln, nach END_DATE abschneiden, nach Datum sortieren
3) prüfen: kein Datum doppelt, Zahl der Statements pro Jahr wie erwartet
4) Tabelle schreiben: data/interim/statement_urls.csv
5) jedes Statement laden: data/raw/statements/{YYYYMMDD}.htm

Alles läuft über fetch_cached: Was schon auf der Platte liegt, wird nicht neu geladen.
Bricht das Skript ab (z. B. Timeout), einfach neu starten, es macht dort weiter.

Achtung: Auch die Kalenderseite liegt danach im Cache und bleibt auf dem Stand
des ersten Laufs. Für spätere Sitzungen die Datei
data/raw/calendar_pages/fomccalendars.htm von Hand entfernen, END_DATE und
SPECIAL_COUNTS anpassen und neu starten.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

import pandas as pd

from src.fed_texts import calendar_statement_links, fetch_cached, historical_statement_links
from src.paths import INTERIM_DIR, RAW_DIR

BASE_URL = "https://www.federalreserve.gov/monetarypolicy/"

FIRST_YEAR = 1999
LAST_HISTORICAL_YEAR = 2020

# Letztes Statement, das in den Datensatz gehört (YYYYMMDD). Vorläufig: die
# Sitzung vom 09.12.2026. Ob sie in die Auswertung gehört, wird in Schritt 3.1 entschieden.
END_DATE = "20261209"

# Erwartete Zahl der Statements pro Jahr. Regulär sind es 8 Sitzungen.
# Abweichungen laut Notebook 01 (Stand 09.12.2026):
REGULAR_COUNT = 8
SPECIAL_COUNTS = {
    1999: 6,    # Statements nach jeder Sitzung erst ab Mai 1999
    2001: 11,   # 3 Conference Calls
    2007: 10,   # 2 Conference Calls
    2008: 11,   # 3 Conference Calls
    2010: 9,    # 1 Conference Call
    2019: 9,    # 11.10. zusätzlich
    2020: 10,   # 7 reguläre Sitzungen + 3 außerplanmäßige Statements im März
    2025: 9,    # 22.08. = Statement on Longer-Run Goals, keine Zinsentscheidung
}

CALENDAR_PAGES_DIR = RAW_DIR / "calendar_pages"
STATEMENTS_DIR = RAW_DIR / "statements"
URL_TABLE_PATH = INTERIM_DIR / "statement_urls.csv"


def collect_statement_links():
    """Lädt alle Übersichtsseiten (mit Cache) und gibt alle Statement-Links als Liste zurück."""
    rows = []

    for year in range(FIRST_YEAR, LAST_HISTORICAL_YEAR + 1):
        page_name = f"fomchistorical{year}.htm"
        page_url = BASE_URL + page_name
        page_html = fetch_cached(page_url, CALENDAR_PAGES_DIR / page_name)

        year_rows = historical_statement_links(page_html, page_url)
        print(year, len(year_rows))
        rows.extend(year_rows)

    calendar_name = "fomccalendars.htm"
    calendar_url = BASE_URL + calendar_name
    calendar_html = fetch_cached(calendar_url, CALENDAR_PAGES_DIR / calendar_name)

    calendar_rows = calendar_statement_links(calendar_html, calendar_url)
    print("Kalenderseite", len(calendar_rows))
    rows.extend(calendar_rows)

    return rows


def check_counts_per_year(table):
    """Bricht mit AssertionError ab, wenn ein Jahr nicht die erwartete Zahl an Statements hat."""
    last_year = int(END_DATE[:4])

    for year in range(FIRST_YEAR, last_year + 1):
        expected = SPECIAL_COUNTS.get(year, REGULAR_COUNT)
        found = (table["date"].str[:4] == str(year)).sum()
        assert found == expected, f"{year}: erwartet {expected} Statements, gefunden {found}"


def main():
    # 1) + 2) Links sammeln, abschneiden, sortieren
    rows = collect_statement_links()

    table = pd.DataFrame(rows)
    table = table[table["date"] <= END_DATE]
    table = table.sort_values("date")
    table = table.reset_index(drop=True)

    # 3) Prüfungen
    assert table["date"].is_unique, "mindestens ein Datum kommt doppelt vor"
    check_counts_per_year(table)
    print("Statements gesamt:", len(table))

    # 4) Tabelle schreiben
    # Beim Einlesen später: pd.read_csv(pfad, dtype={"date": str}, keep_default_na=False)
    # Sonst wird date zur Zahl und die leere Überschrift der Kalenderzeilen zu NaN.
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(URL_TABLE_PATH, index=False)
    print("geschrieben:", URL_TABLE_PATH)

    # 5) Statements laden (1 s Pause je echter Anfrage steckt in fetch_cached)
    for i in range(len(table)):
        date = table["date"].iloc[i]
        url = table["url"].iloc[i]
        fetch_cached(url, STATEMENTS_DIR / f"{date}.htm")

        if (i + 1) % 25 == 0:
            print("geladen:", i + 1, "von", len(table))

    files = list(STATEMENTS_DIR.glob("*.htm"))
    assert len(files) == len(table), f"{len(files)} Dateien, aber {len(table)} Zeilen in der Tabelle"
    print("fertig:", len(files), "Statements in", STATEMENTS_DIR)


if __name__ == "__main__":
    main()
