# IB Steuerberichte – Version 1.7.1

**Python-basierte Erstellung steuerlicher Finanzberichte und Portfolioauswertungen**

IB Steuerberichte ist eine Software zur automatisierten Aufbereitung und Auswertung von Wertpapiertransaktionen und Kapitalerträgen auf Grundlage von Broker-Abrechnungsdaten von Interactive Brokers (IBKR).

Die Anwendung bereitet umfangreiche Transaktionsdaten strukturiert auf und unterstützt Anleger bei der Erstellung ihrer jährlichen steuerlichen Finanzübersichten.

## Funktionsumfang

- Import und Verarbeitung von Broker-CSV-Dateien
- Steuerliche Jahresauswertungen
- Ermittlung realisierter Gewinne und Verluste
- Auswertung von Aktien, Anleihen und weiteren Wertpapieren
- Auswertung von Optionen, Futures und CFDs
- Berücksichtigung von Dividenden und Quellensteuern
- Auswertung von Devisentransaktionen
- Berücksichtigung von Zinsen und Gebühren
- Berücksichtigung von Aktiensplits
- Auswertung von Wertpapierleihgeschäften
- Erstellung strukturierter HTML-Berichte
- Optionaler Excel-Export der Transaktionsdaten
- Aufbereitung von Transaktionsdaten für Portfolio Performance
- Statistische Auswertungen und Renditeberechnungen einschließlich TTWROR
- Optionaler Community-Vergleich

## Technische Grundlagen

Die Anwendung basiert auf Python und verwendet unter anderem folgende Bibliotheken:

- pandas
- NumPy
- yfinance
- curl_cffi
- openpyxl (für den optionalen Excel-Export)

## Excel-Export

`report.createReport(job_id, jahr, xlsReport='yes')` aktiviert den Excel-Export. Bei Aufruf über `convert.py` steht `yes` im achten Feld der `id.txt`. Standardmäßig ist der Export ausgeschaltet.

Wenn Transaktionsdaten vorliegen, entsteht pro Konto eine `.xlsx`-Datei mit dem Tabellenblatt `Transaktionen` im Reportverzeichnis. Die Datei enthält die ausgewerteten Buchungen als Datenwerte. Der Export benötigt keine Excel-Vorlage.

## Online-Anwendung und weitere Informationen

Weitere Informationen zur Anwendung IB Steuerberichte sowie zu ihrer Nutzung finden sich auf:

**https://t4ri.de**

## Rechtlicher Hinweis

Die Software dient der Unterstützung bei der Aufbereitung steuerlich relevanter Finanzdaten. Die erzeugten Auswertungen ersetzen keine individuelle steuerliche Beratung. Die Ergebnisse sind eigenverantwortlich auf Vollständigkeit und Richtigkeit zu prüfen.

### Lizenz

Der Quellcode wird unter einer proprietären Source-Available-Lizenz zur technischen und fachlichen Einsicht veröffentlicht.

Die Veröffentlichung dient der Transparenz und Nachvollziehbarkeit der Berechnungsverfahren. Eine kommerzielle Weiterverwendung bedarf der ausdrücklichen Genehmigung des Rechteinhabers.

Weitere Informationen: [LICENSE.md](LICENSE.md)
