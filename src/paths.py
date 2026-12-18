"""Zentrale Pfade des Projekts.

PROJECT_ROOT zeigt auf den Repo-Ordner, egal von wo ein Skript
oder Notebook gestartet wird. Alle anderen Pfade (DATA_DIR, ...)
werden daraus abgeleitet.
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# data/ liegt nicht im Repo (.gitignore). Die Ordner werden vom Code angelegt,
# sobald die erste Datei geschrieben wird (mkdir in fetch_cached bzw. im Skript).
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"            # unveränderte Downloads (Roh-HTML)
INTERIM_DIR = DATA_DIR / "interim"    # Zwischenstände, z. B. statement_urls.csv
RESULTS_DIR = PROJECT_ROOT / "reports" / "ergebnisse"
