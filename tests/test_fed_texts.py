"""Tests für src/fed_texts.py. Keiner dieser Tests braucht das Internet.

Die HTML-Schnipsel unten sind von Hand nachgebaut (gleiche Linktexte, Adressen
und Überschriften wie auf federalreserve.gov), sie stammen nicht von der echten Seite.
"""
import pytest
import requests

import src.fed_texts as fed_texts
from src.fed_texts import calendar_statement_links, fetch_cached, historical_statement_links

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
