# Hypothesen

Bestätigende Hauptfragen werden vor dem jeweiligen Lauf festgelegt und committet.
Der Commit-Zeitstempel auf GitHub belegt die Reihenfolge. Vorab festgelegte Regeln
werden nicht nachträglich angepasst – Abweichungen stehen unten als markierter Nachtrag.

Explorative Checks sind im Notebook als „explorativ, nicht bestätigend“ markiert und
werden erst durch einen eigenen, vorab festgelegten Test zum Ergebnis.

---

## H1 (bestätigend) – Stufe 1 · festgelegt 09.12.2026, vor jedem Lauf

**Aussage:** qwen3.5:9b zero-shot (temperature 0) klassifiziert Sätze als
hawkish / dovish / neutral deutlich besser als TF-IDF + LogReg.

**Daten:** Testteil des festen Splits aus Schritt 2.1. Sätze aus demselben Dokument
liegen auf derselben Seite des Splits (Gruppe = Dokument, ersatzweise Jahr, falls
Trillion Dollar Words keine Dokument-Spalte hat).

**Maß:** F1 macro über die drei Klassen
- ΔF1 = F1_LLM − F1_TFIDF (in Prozentpunkten)
- Fehlerreduktion FR = (F1_LLM − F1_TFIDF) / (1 − F1_TFIDF)

**Bestätigt, wenn beide Bedingungen gelten:**
1. FR ≥ 15 %
2. Das 95-%-Konfidenzintervall für ΔF1 aus dem Paired Bootstrap
   (1.000 Ziehungen mit Zurücklegen, fester Seed, beide Verfahren auf denselben
   gezogenen Sätzen) liegt komplett über 0

**Widerlegt, wenn:** eine der beiden Bedingungen verfehlt wird – auch dann,
wenn das LLM knapp vorn liegt.

**Erwartet:** ΔF1 zwischen 10 und 20 pp. Ein Wert deutlich darüber bestätigt H1
trotzdem, ist aber Anlass, auf Leakage zu prüfen (kennt das LLM die TDW-Sätze
aus seinem Training?).

**Begründung:** Das LLM erfasst Kontext und Verneinung („will not raise rates“),
TF-IDF bewertet nur gewichtete Einzelwörter ohne Reihenfolge.

**Risiko:** TF-IDF + LogReg wird auf den TDW-Labels trainiert und lernt damit die
Konvention der Annotatoren. Das LLM sieht die Labels nie.

**Wörterbuch (Loughran-McDonald):** misst positiv/negativ statt hawkish/dovish,
wird nur als Untergrenze berichtet und ist kein Teil des Urteils.

---

## Regel für den Thinking-Test (Schritt 2.2) · festgelegt 09.12.2026, vor dem Lauf

**Daten:** 200 Sätze, zufällig aus dem Trainingsteil des festen Splits (Seed 42),
beide Einstellungen auf denselben Sätzen. Der Testteil bleibt unberührt.
**Modell:** qwen3.5:9b zero-shot, temperature 0, sonst identischer Prompt.

**Thinking wird gewählt, wenn alle Bedingungen gelten:**
1. ΔF1 = F1_mit − F1_ohne ≥ 10 pp
2. 95-%-KI für ΔF1 aus dem Paired Bootstrap (1.000 Ziehungen, Seed 42) liegt über 0
3. Gesamtlauf ≤ 16 h, berechnet als mittlere s/Satz mit Thinking im Test ×
   (Sätze im TDW-Testteil + Statement-Sätze aus Schritt 1.1)

**Sonst:** ohne Thinking. Die gewählte Einstellung gilt für den TDW-Testteil (H1)
und für die Bewertung der Statements in Stufe 2.

---

## H2–H4 (bestätigend) – Stufe 2

[PLATZHALTER]

---

## Nachträge

### Nachtrag 1 – H1, Daten · 17.12.2026, vor dem Split und vor jedem Lauf

**Anlass:** Trillion Dollar Words hat keine Dokument-Spalte. Die Ersatzgruppe `year`
ist unzuverlässig: Von 193 Sätzen mit Jahreszahl im Text nennen 70 (36,3 %) ein Jahr,
das mehr als 3 Jahre nach `year` liegt (Untergrenze, explorativer Check in Notebook 02).
Von 46 mehrfach vorkommenden Sätzen haben 5 widersprüchliche Labels.

**Änderung:** Statt nach Gruppe wird so gesplittet:
1. Sätze mit widersprüchlichen Labels werden komplett entfernt (5 Sätze, 11 Zeilen)
2. Die übrigen exakten Duplikate werden auf eine Zeile reduziert (41 Sätze)
3. Geschichteter Zufallssplit nach Label, 80/20, Seed 42

**Unverändert:** Maß, Kriterien, Erwartung und Bootstrap von H1 sowie die Regel für den
Thinking-Test.

**Grenze:** Ähnlich formulierte Sätze aus demselben Dokument können auf beiden Seiten
des Splits liegen. Das macht die Ergebnisse beider Verfahren eher zu optimistisch.
