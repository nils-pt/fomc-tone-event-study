"""Tests für src/fed_texts.py. Keiner dieser Tests braucht das Internet.

Die HTML-Schnipsel unten sind von Hand nachgebaut (gleiche Linktexte, Adressen
und Überschriften wie auf federalreserve.gov), sie stammen nicht von der echten Seite.
"""
from pathlib import Path

import pytest
import requests

import src.fed_texts as fed_texts
from src.fed_texts import (
    calendar_statement_links,
    fetch_cached,
    historical_statement_links,
    statement_paragraphs,
)

HISTORICAL_HTML = """
<html><body>
<a href="/default.htm">Back to Home</a>

<div class="panel">
  <h5>January 28-29 Meeting - 2020</h5>
  <a href="/newsevents/pressreleases/monetary20200129a.htm">Statement</a>
  <a href="/monetarypolicy/fomcminutes20200129.htm">Minutes</a>
</div>

<div class="panel">
  <h5>March 2 (unscheduled) Meeting - 2020</h5>
  <a href="/newsevents/pressreleases/monetary20200303a.htm">Statement</a>
</div>
</body></html>
"""

CALENDAR_HTML = """
<html><body>
<a href="/newsevents/pressreleases/monetary20220126a.htm">HTML</a>
<a href="/newsevents/pressreleases/monetary20220126a1.htm">Implementation Note</a>
<a href="/monetarypolicy/files/monetary20220126a1.pdf">PDF</a>
<a href="/monetarypolicy/fomcminutes20220126.htm">HTML</a>
</body></html>
"""


def make_response(status_code, content):
    """Baut eine Server-Antwort von Hand, damit der Test ohne Internet auskommt."""
    response = requests.Response()
    response.status_code = status_code
    response._content = content
    return response


def no_sleep(seconds):
    """Ersatz für time.sleep, damit die Tests nicht je 1 s warten."""
    return None


# --- fetch_cached -------------------------------------------------------------

def test_fetch_cached_reads_existing_file_without_network(tmp_path):
    cache_path = tmp_path / "page.htm"
    cache_path.write_text("HALLO", encoding="utf-8")

    result = fetch_cached("http://gibt-es-nicht.invalid/", cache_path)

    assert result == "HALLO"


def test_fetch_cached_downloads_once_and_removes_bom(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, headers, timeout):
        calls.append(url)
        return make_response(200, b"\xef\xbb\xbf<p>rates \xe2\x80\x94 unchanged</p>\r\n")

    monkeypatch.setattr(fed_texts.requests, "get", fake_get)
    monkeypatch.setattr(fed_texts.time, "sleep", no_sleep)

    cache_path = tmp_path / "sub" / "page.htm" 
    first = fetch_cached("http://test.invalid/page.htm", cache_path)
    second = fetch_cached("http://test.invalid/page.htm", cache_path)

    assert first == "<p>rates — unchanged</p>\n"  
    assert second == first
    assert len(calls) == 1                            


def test_fetch_cached_does_not_cache_error_pages(tmp_path, monkeypatch):
    def fake_get(url, headers, timeout):
        return make_response(404, b"Page not found")

    monkeypatch.setattr(fed_texts.requests, "get", fake_get)
    monkeypatch.setattr(fed_texts.time, "sleep", no_sleep)

    cache_path = tmp_path / "missing.htm"

    with pytest.raises(requests.HTTPError):
        fetch_cached("http://test.invalid/missing.htm", cache_path)

    assert not cache_path.exists()


# --- Links ----------------------------------------------------------------------

def test_historical_statement_links_keeps_only_statements():
    page_url = "https://www.federalreserve.gov/monetarypolicy/fomchistorical2020.htm"

    rows = historical_statement_links(HISTORICAL_HTML, page_url)

    assert len(rows) == 2

    assert rows[0]["date"] == "20200129"
    assert rows[0]["url"] == "https://www.federalreserve.gov/newsevents/pressreleases/monetary20200129a.htm"
    assert rows[0]["heading"] == "January 28-29 Meeting - 2020"
    assert rows[0]["source"] == "historical"

    assert rows[1]["date"] == "20200303"
    assert rows[1]["heading"] == "March 2 (unscheduled) Meeting - 2020"


def test_calendar_statement_links_excludes_implementation_note():
    page_url = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"

    rows = calendar_statement_links(CALENDAR_HTML, page_url)

    assert len(rows) == 1
    assert rows[0]["date"] == "20220126"
    assert rows[0]["url"] == "https://www.federalreserve.gov/newsevents/pressreleases/monetary20220126a.htm"
    assert rows[0]["heading"] == ""
    assert rows[0]["source"] == "calendar"


# --- Statement-Text --------------------------------------------------------------
# Die Fixtures sind echte, unveränderte Seiten aus dem Cache (data/raw/statements/).
# Fed-Texte sind gemeinfrei (US-Bundesbehörde), deshalb dürfen sie ins Repo.
# Die erwarteten Werte sind aus dem HTML abgelesen, nicht aus der Parser-Ausgabe.
#   19990518  altes Layout, Text in Tabellen
#   20051213  altes Layout, Fußzeile steht im äußersten <p> VOR dem Text
#   20100810  Layout ab 2006 (div#article), Fußnote, Gegenstimme
#   20261209  neuestes Layout, Pressekontakt und Implementation Note

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def read_fixture(date):
    path = FIXTURES_DIR / f"statement_{date}.htm"
    return path.read_text(encoding="utf-8")


def test_statement_paragraphs_old_layout_1999():
    paragraphs = statement_paragraphs(read_fixture("19990518"))

    assert len(paragraphs) == 2
    assert paragraphs[0] == (
        "The Federal Reserve released the following statement after today's "
        "Federal Open Market Committee meeting:"
    )
    assert paragraphs[1].startswith("While the FOMC did not take action today")
    assert paragraphs[1].endswith("may no longer be consistent with containing inflation.")


def test_statement_paragraphs_old_layout_footer_before_text_2005():
    paragraphs = statement_paragraphs(read_fixture("20051213"))

    assert len(paragraphs) == 5
    assert paragraphs[0] == (
        "The Federal Open Market Committee decided today to raise its target "
        "for the federal funds rate by 25 basis points to 4-1/4 percent."
    )
    assert paragraphs[3].startswith("Voting for the FOMC monetary policy action were:")
    assert paragraphs[4].startswith("In a related action, the Board of Governors")


def test_statement_paragraphs_article_footnote_and_dissent_2010():
    paragraphs = statement_paragraphs(read_fixture("20100810"))

    assert len(paragraphs) == 7
    assert paragraphs[0].startswith("Information received since the Federal Open Market Committee met in June")
    assert paragraphs[6].startswith("Voting against the policy was Thomas M. Hoenig")

    # Fußnotenzeichen weg: Der Satz geht direkt weiter, ohne "1" dazwischen
    assert "in longer-term Treasury securities. The Committee will continue" in paragraphs[3]

    # Fußnote unten auf der Seite weg
    for paragraph in paragraphs:
        assert "Return to text" not in paragraph


def test_statement_paragraphs_article_removes_page_text_2026():
    paragraphs = statement_paragraphs(read_fixture("20261209"))

    assert len(paragraphs) == 4
    assert paragraphs[0] == (
        "The Federal Open Market Committee approved the following statement "
        "for release by a 12-0 vote:"
    )
    assert paragraphs[1].startswith("The Committee decided to raise the target range")
    assert paragraphs[3].startswith("Inflation remains elevated.")

    for paragraph in paragraphs:
        assert not paragraph.startswith("For media inquiries")
        assert not paragraph.startswith("Implementation Note issued")


@pytest.mark.parametrize("date", ["19990518", "20051213", "20100810", "20261209"])
def test_statement_paragraphs_clean_text(date):
    paragraphs = statement_paragraphs(read_fixture(date))

    for paragraph in paragraphs:
        assert paragraph == paragraph.strip()
        assert "  " not in paragraph
        assert "\n" not in paragraph
        assert "Last update" not in paragraph
        assert "For immediate release" not in paragraph
        assert "Monetary policy Home" not in paragraph


ARTICLE_SPECIAL_HTML = """
<html><body><div id="article">
  <div class="heading col-xs-12 col-sm-8 col-md-8">
    <p class="article__time">October 11, 2019</p>
    <h3 class="title">Statement Regarding Monetary Policy Implementation</h3>
  </div>
  <div class="col-xs-12 col-sm-8 col-md-8">
    <p>First paragraph.</p>
    <ul><li>Point one.</li><li>Point two.</li></ul>
    <blockquote>"Quoted directive."</blockquote>
    <p><a href="/other.htm">Statement Regarding Something Else</a></p>
    <h4>Related Information</h4>
    <p>Text after the heading.</p>
  </div>
</div></body></html>
"""


def test_statement_paragraphs_lists_quotes_links_and_related_information():
    paragraphs = statement_paragraphs(ARTICLE_SPECIAL_HTML)

    assert paragraphs == [
        "First paragraph.",
        "Point one.",
        "Point two.",
        '"Quoted directive."',
    ]


# Wie 20030318: HTML-Kommentar mitten im Text, <p> nicht geschlossen
OLD_LAYOUT_COMMENT_HTML = """
<html><body>
<FONT SIZE="+1">For immediate release</FONT>
<P>
<TABLE WIDTH="600"><TR><TD>
<!-- DO NOT REMOVE:  Wireless Generation -->
<p>
First paragraph.
<p>
Second paragraph.
<p>
<!-- DO NOT REMOVE:  Wireless Generation -->
<a href="../default.htm">2003 Monetary policy</a>
<b>Last update: March 21, 2003</b>
</TD></TR></TABLE>
</body></html>
"""


def test_statement_paragraphs_old_layout_drops_comments():
    paragraphs = statement_paragraphs(OLD_LAYOUT_COMMENT_HTML)

    assert paragraphs == ["First paragraph.", "Second paragraph."]
