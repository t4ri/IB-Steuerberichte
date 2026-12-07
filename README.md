# IB Steuerberichte – Version 1.7.1

**Kostenloser Steuerbericht für Interactive Brokers: Kapitalerträge aus dem IBKR-Kontoauszug für die deutsche Steuererklärung aufbereiten – nachvollziehbar bis zur einzelnen Buchung.**

IB Steuerberichte liest den Standard-Kontoauszug von Interactive Brokers im CSV-Format ein und erstellt daraus eine Finanzübersicht mit allen steuerlich relevanten Erträgen: Aktien, Optionen, Futures, Dividenden, Zinsen und Devisen, jede Buchung in Euro umgerechnet und nach dem FIFO-Prinzip zugeordnet.

Dieses Repository enthält den Berechnungscode der Online-Anwendung auf t4ri.de. Er ist öffentlich, damit jeder nachvollziehen kann, wie die Werte im Bericht entstehen.

> **Du willst nur deinen Steuerbericht?** Dafür brauchst du keinen Code und keine Installation:
> **[Kostenlosen Steuerbericht erstellen auf t4ri.de →](https://t4ri.de/ibkr-steuererklaerung/)**

---

## Für wen ist das?

- Anleger mit Depot bei **Interactive Brokers** sowie bei **LYNX** und **CapTrader**, die den Kontoauszug von Interactive Brokers nutzen
- Steuerpflichtige in **Deutschland**, die ihre Kapitalerträge für die Anlage KAP aufbereiten müssen
- Besonders **aktive Trader und Optionshändler**: Stillhaltergeschäfte, Glattstellungen, Ausübungen und Zuweisungen werden einzeln ausgewertet
- Wer die Ergebnisse eines anderen Steuertools **gegenprüfen** möchte

Grundlage ist der normale Aktivitäts-Kontoauszug als CSV-Datei. Eine Flex Query musst du nicht einrichten. Wie du den Kontoauszug erstellst, zeigt die [Schritt-für-Schritt-Anleitung](https://t4ri.de/optionen/erstellung-der-finanzuebersicht/ib-csv-kontoauszug-erstellen/).

## Funktionsumfang

**Steuerliche Auswertung**

- Realisierte Gewinne und Verluste nach dem FIFO-Prinzip, auch über mehrere Jahre
- Aktien, ETFs, Anleihen, US-Schatzanweisungen, Treasury Bills und Optionsscheine
- Optionen: Stillhalterprämien, Glattstellungen, Ausübungen, Zuweisungen und Cash Settlements
- Futures, CFDs und Forex-CFDs
- Dividenden, Ausgleichszahlungen und Quellensteuern
- Haben- und Sollzinsen, Zinsen aus Wertpapierleihe
- Gebühren, Aktiensplits und wertlose Ausbuchungen
- Devisengewinne und -verluste aus Fremdwährungsbeständen

**Ausgabe**

- Strukturierter HTML-Bericht mit Summen und Detailtabellen
- Optionaler Excel-Export der ausgewerteten Buchungen (ein `.xlsx` je Konto)
- Aufbereitung der Transaktionen für [Portfolio Performance](https://www.portfolio-performance.info/)
- Statistische Auswertungen und Renditeberechnung einschließlich TTWROR, optional mit Community-Vergleich

## So wird gerechnet

- **Euro-Umrechnung:** Jede Einnahme und Ausgabe in Fremdwährung wird zum Tageskurs in Euro umgerechnet, beim Kauf und beim Verkauf getrennt. Vorrangig gelten die Kurse aus dem Kontoauszug; fehlt ein Kurs, wird der Referenzkurs der Europäischen Zentralbank verwendet.
- **FIFO über mehrere Jahre:** Werden Kontoauszüge mehrerer Jahre übergeben, ordnet der Bericht Verkäufe auch Käufen aus Vorjahren zu. Vorjahre werden dabei nur vorbereitet, ausgewertet wird das gewählte Berichtsjahr.
- **Mehrere Konten:** Enthält der Kontoauszug mehrere Konten, entsteht je Konto ein eigener Bericht.
- **Große Depots:** Ab 1.500 Transaktionen pro Jahr wird die Übersicht auf mehrere Teilberichte aufgeteilt.

## Bekannte Grenzen und Vereinfachungen

- **Long-Optionen:** Gezahlte Prämien werden im Jahr des Kaufs als Kosten erfasst, nicht erst bei Verkauf, Ausübung oder Verfall.
- **Glattstellung aus Vorjahren:** Glattstellungen von Stillhalterpositionen, die in einem Vorjahr eröffnet wurden, werden als Verlust erfasst. Hintergrund und Alternativen erklärt die [FAQ](https://t4ri.de/optionen/erstellung-der-finanzuebersicht/faq/).
- **Investmentfonds:** Angaben für die Anlage KAP-INV (Teilfreistellung, Vorabpauschale) solltest du gesondert prüfen.
- **Unvollständige Kontoauszüge:** Der IB-Kontoauszug ist gelegentlich lückenhaft, besonders bei Buchungen am 31. Dezember. Fehlende Transaktionen kannst du in der CSV-Datei ergänzen.

## Projektstruktur

| Datei | Aufgabe |
| --- | --- |
| `convert.py` | Einstiegspunkt: liest die Jobparameter und startet die Auswertung |
| `report.py` | Steuert den Ablauf und definiert die einzelnen Berichtsteile |
| `mainreport.py` | Gemeinsame Basisklasse aller Berichtsteile |
| `csvData.py` | Einlesen und Aufteilen der IB-CSV-Dateien nach Konto, Jahr und Abschnitt |
| `securities.py` | Aktien, Anleihen, Treasury Bills, Optionsscheine und CFDs |
| `option.py` | Optionen einschließlich Stillhaltergeschäften |
| `futures.py` | Futures |
| `devisen.py` | Devisengewinne und -verluste |
| `currency.py` | Wechselkurse, Abruf der EZB-Referenzkurse |
| `splits.py` | Aktiensplits |
| `depot.py` | Depotbestände je Wertpapier |
| `htmlReport.py` | Erstellung des HTML-Berichts |
| `xlsReport.py` | Optionaler Excel-Export |
| `portperf.py` | Export für Portfolio Performance |
| `t4statistic.py` | Statistik, TTWROR und Community-Vergleich |
| `chart.py` | Diagramme im Bericht |

## Lokale Ausführung

Die einfachste Nutzung ist die [Online-Anwendung](https://t4ri.de/ibkr-steuererklaerung/). Für technisch Interessierte hier der Ablauf im Code (beachte den Hinweis am Ende dieses Abschnitts):

**Voraussetzungen**

```bash
pip install pandas numpy yfinance curl_cffi openpyxl
```

`openpyxl` wird nur für den Excel-Export benötigt. Für die EZB-Wechselkurse ist eine Internetverbindung nötig.

**Verzeichnisstruktur je Auswertung**

```
<job-id>/
├── id.txt       # Jobparameter (eine Zeile, kommagetrennt)
├── csv/         # IB-Kontoauszüge als .csv oder .zip
└── report/      # hier entstehen die Berichte
```

**Jobparameter in `id.txt`**

Die Datei enthält eine Zeile mit 7 oder 8 kommagetrennten Feldern. Die ersten beiden Felder werden von `convert.py` nicht ausgewertet.

| Feld | Bedeutung |
| --- | --- |
| 3 | Berichtsjahr, z. B. `2025` |
| 4 | Export für Portfolio Performance (`no` = aus) |
| 5 | Ertragswechsel im Portfolio-Performance-Export (`yes` / `no`) |
| 6 | `0` blendet die Finanzübersicht aus |
| 7 | Statistik (`no`, oder `community` für den Community-Vergleich) |
| 8 | Excel-Export (`yes` / `no`, optional, Standard `no`) |

**Aufruf**

```bash
python convert.py <job-id>
```

Alternativ direkt aus Python:

```python
import report
report.createReport('<job-id>', 2025, xlsReport='yes')
```

> **Hinweis zur lokalen Ausführung:** Beim Start liest `report.py` Referenzdateien aus dem Ordner `data/` (`abr_code.csv`, `abr_st.csv`, `abr_st2.csv`, `abr_st3.csv`). Diese Dateien gehören zu den nicht veröffentlichten Referenzdaten (siehe [LICENSE.md](LICENSE.md), Abschnitt 4) und sind nicht Teil dieses Repositorys. Ohne sie ist eine lokale Ausführung nicht möglich. Der veröffentlichte Code dient der Einsicht und Prüfung der Berechnungsverfahren; für eigene Auswertungen nutze bitte die [Online-Anwendung](https://t4ri.de/ibkr-steuererklaerung/).

## Feedback und Fehler melden

Du hast einen Fehler gefunden oder ein Ergebnis weicht von deiner Erwartung ab? Lege gern ein [Issue](https://github.com/t4ri/IB-Steuerberichte/issues) an. Bitte veröffentliche dabei **keine echten Kontoauszüge** und keine persönlichen Daten, sondern beschreibe den Fall oder nutze anonymisierte Beispielwerte.

Weitere Informationen, Anleitungen und Neuigkeiten findest du auf **[t4ri.de](https://t4ri.de/category/ib-broker-finanzuebersicht/)**.

## Rechtlicher Hinweis

Die Software dient der Unterstützung bei der Aufbereitung steuerlich relevanter Finanzdaten. Die erzeugten Auswertungen ersetzen keine individuelle steuerliche Beratung. Die Ergebnisse sind eigenverantwortlich auf Vollständigkeit und Richtigkeit zu prüfen.

## Lizenz

**Source available, kein Open Source.** Der Quellcode ist zur Einsicht und Prüfung veröffentlicht. Private, wissenschaftliche und nichtkommerzielle Prüfung ist erlaubt. Kommerzielle Nutzung, die Integration in andere Produkte und der Betrieb eigener Online-Dienste auf Basis dieses Codes sind nur mit ausdrücklicher Genehmigung des Rechteinhabers gestattet.

Details: [LICENSE.md](LICENSE.md) · Copyright © 2026 Thorsten Riemer – [t4ri.de](https://t4ri.de)
