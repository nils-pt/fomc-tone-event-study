"""Zentrale Pfade des Projekts.

PROJECT_ROOT zeigt auf den Repo-Ordner, egal von wo ein Skript
oder Notebook gestartet wird. Alle anderen Pfade (DATA_DIR, ...)
werden daraus abgeleitet.
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent