import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Comment, NavigableString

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

# --- Statement-Text (HTML -> Absätze) -----------------------------------------
# Hinweis: Die Funktionen ab hier sind mit KI (Claude) geschrieben, siehe README.

# Absätze, die zur Webseite gehören und nicht zum Statement. Geprüft über alle
# 235 Statements 1999-2026 (Liste der kurzen Absätze, 19.12.2026).
BOILERPLATE_PATTERNS = [
    re.compile(r"^For immediate release$"),
    re.compile(r"^For media inquiries"),
    re.compile(r"^Implementation Note issued"),
    re.compile(r"^More information .* may be found"),
    # Fußnote unten auf der Seite: "1. The Open Market Desk ... Return to text"
    re.compile(r"^\d+\.\s.*Return to text$"),
]

# Fußzeile der alten Seiten (1999-2005): "2003 Monetary policy Home | ... Last update: ..."
OLD_FOOTER_PATTERN = re.compile(r"^\d{4} Monetary policy|Last update:")


def clean_whitespace(text):
    """Ersetzt jede Folge von Leerzeichen, Tabs und Zeilenumbrüchen durch ein Leerzeichen."""
    return re.sub(r"\s+", " ", text).strip()


def is_boilerplate(text):
    """True, wenn der Absatz leer ist oder auf eines der BOILERPLATE_PATTERNS passt."""
    if text == "":
        return True

    for pattern in BOILERPLATE_PATTERNS:
        if pattern.search(text):
            return True

    return False


def is_link_only(tag):
    """True, wenn der ganze Text des Tags aus Links besteht.

    Solche Absätze sind Verweise auf andere Seiten, z. B. "Statement Regarding
    Purchases of Treasury Securities ..." (2012-2014) oder die Liste der
    Zentralbanken am 09.05.2010.
    """
    links = tag.find_all("a")
    if len(links) == 0:
        return False

    link_parts = []
    for link in links:
        link_parts.append(link.get_text())
    link_text = clean_whitespace(" ".join(link_parts))

    return link_text == clean_whitespace(tag.get_text())


def article_blocks(article):
    """Rohe Absätze aus dem Layout ab 2006 (div id="article").

    Der Text steht im Block mit der Klasse col-sm-8, der NICHT die Klasse
    heading hat (dort stehen Datum, Titel und Uhrzeit). Gelesen werden nur die
    direkten Kinder dieses Blocks:
        p           ein Absatz (außer reine Link-Absätze)
        ul / ol     jeder Listenpunkt ein Absatz (2019-10-11)
        blockquote  zitierte Weisung an den Open Market Desk (2019-10-11)
        Text        Absatz ohne p-Tag (2009-06-24, Abstimmung)
        h4          "Related Information" -> ab hier nichts mehr
    Alles andere (div mit Anhängen, hr) wird übersprungen.
    """
    content = None
    for div in article.find_all("div", recursive=False):
        classes = div.get("class", [])
        if "col-sm-8" in classes and "heading" not in classes:
            content = div
            break

    if content is None:
        raise ValueError("Kein Textblock (col-sm-8) im div#article gefunden")

    blocks = []

    for child in content.children:
        if isinstance(child, NavigableString):
            blocks.append(str(child))
        elif child.name == "p":
            if not is_link_only(child):
                blocks.append(child.get_text())
        elif child.name in ("ul", "ol"):
            for item in child.find_all("li"):
                blocks.append(item.get_text())
        elif child.name == "blockquote":
            blocks.append(child.get_text())
        elif child.name == "h4":
            break

    return blocks


def old_layout_blocks(soup):
    """Rohe Absätze aus dem alten Layout (1999-2005, kein div#article).

    Dort sind die <p>-Tags nicht geschlossen. html.parser verschachtelt sie
    deshalb: Das erste <p> enthält alle folgenden. Darum zählt jedes Textstück
    nur zu dem <p>, das es am nächsten umschließt (find_parent("p")).
    Die Fußzeile ("2003 Monetary policy ... Last update") wird übersprungen.
    """
    blocks = []

    for paragraph in soup.body.find_all("p"):
        parts = []
        for piece in paragraph.find_all(string=True):
            if piece.find_parent("p") is paragraph:
                parts.append(str(piece))
        text = " ".join(parts)

        # Fußzeile überspringen, nicht abbrechen: Am 13.12.2005 steht sie im
        # ersten, äußersten <p>, also VOR den Absätzen des Statements.
        if OLD_FOOTER_PATTERN.search(clean_whitespace(text)):
            continue

        blocks.append(text)

    return blocks


def statement_paragraphs(page_html):
    """Gibt den Text eines Statements als Liste von Absätzen zurück.

    Schritte:
    1. Skripte, Styles, HTML-Kommentare und Fußnotenzeichen (<sup>) entfernen,
       <br> durch ein Leerzeichen ersetzen
    2. Layout erkennen: ab 2006 gibt es div id="article", davor nicht
    3. Rohe Absätze holen (article_blocks bzw. old_layout_blocks)
    4. Leerraum bereinigen, Absätze der Webseite entfernen (is_boilerplate)

    Inhaltliche Absätze bleiben drin, auch wenn sie keinen Tonfall tragen:
    Einleitungssatz ("The Federal Reserve released the following statement ..."),
    Abstimmung ("Voting for the FOMC monetary policy action were ..."),
    Diskontsatz ("In a related action, the Board of Governors ..."). Ob sie in die
    Bewertung eingehen, wird später entschieden, nicht im Parser.
    """
    soup = BeautifulSoup(page_html, "html.parser")

    for tag in soup.find_all(["script", "style", "sup"]):
        tag.decompose()
    for piece in soup.find_all(string=True):
        if isinstance(piece, Comment):
            piece.extract()
    for line_break in soup.find_all("br"):
        line_break.replace_with(" ")

    article = soup.find("div", id="article")
    if article is not None:
        raw_blocks = article_blocks(article)
    else:
        raw_blocks = old_layout_blocks(soup)

    paragraphs = []
    for block in raw_blocks:
        text = clean_whitespace(block)
        if not is_boilerplate(text):
            paragraphs.append(text)

    return paragraphs
