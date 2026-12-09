import csvData
import pandas as pd
import numpy as np
import os
import struct
import logging
from copy import copy
from datetime import date, datetime, timedelta
from mainreport import DevisenBestand, mainReport
from option import optionReport
from futures import futuresReport
from securities import stockReport, anleihenReport, usschatzanweisungReport, optionsscheineReport, cfdReport, forexcfdReport, treasuryBillsReport
from splits import splits
from devisen import devisenReport
import portperf
import htmlReport
import xlsReport
























































































version = '1.8.0'

class cash(mainReport):
    def __init__(self):
        super().__init__()
        self.ertragsRelevant = False
        self.devisenRelevant = False
        self.prepared = False
    
    def createDetailedReport(self):
        if self.prepared:
            return
        self.prepared = True
        data = mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year]
        starts = {}
        td = data.get(self.name, pd.DataFrame())
        for _, row in td.iterrows():
            currency = row['Waehrung']
            if row['Waehrungsuebersicht'] == 'Anfangsbarsaldo' and currency != 'Basiswaehrungsuebersicht':
                starts[currency] = float(row['Gesamt'])
            elif row['Waehrungsuebersicht'] == 'Endbarsaldo' and currency in starts:
                mainReport.setDevise(currency, starts.pop(currency), float(row['Gesamt']))
        transfers = data.get('Geldtransfers', pd.DataFrame())
        for _, row in transfers.iterrows():
            currency, value = row['Waehrung'], row['Betrag']
            mainReport.setDevise(currency)
            kind = 'ET' if value > 0 else 'AT'
            mainReport.devisenKonten[currency].movement(row['Datum'], value, None, False,
                                                        self, row['Tid'], kind, None, kind)
        if self.name in data:
            for currency, bank in td.groupby('Waehrung'):
                if currency in ('EUR', 'Basiswaehrungsuebersicht'):
                    continue
                aggregate = pd.to_numeric(bank.loc[bank['Waehrungsuebersicht'] == 'Kontotransfers', 'Gesamt'], errors='coerce').sum()
                if aggregate and (transfers.empty or not transfers['Waehrung'].eq(currency).any()):
                    mainReport.setCustomerInfo(
                        f'{currency}: Kontotransfers sind im Cash-Bericht nur als Summe vorhanden. '
                        'Ohne einzelne Buchungsdaten ist keine FIFO-Zuordnung m&ouml;glich.', '')

    def getHTML(self):
        return (None,None)

    def renditeDetails(self, rtype=None):
        return None

class quellensteuerReport(mainReport):

    def __init__(self):
        super().__init__()
        self.steuerinland = None
        self.steuerausland = None
        self.ertragsRelevant = False
        self.devisenRelevant = False

    def createDetailedReport(self):
        rep = {'Typ':[],'Tid':[],'Beschreibung':[],'W&auml;hrung':[],'Datum':[],'Betrag':[],'Betrag(EUR)':[]}
        self.steuerinland = 0
        self.steuerausland = 0
        if self.name not in mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year]:
            return
        td = mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year][self.name]
        td = mainReport.convertEUR(td)
        for index, row in td.iterrows():
            if row['info_type'] == 'Data':
                if str(row['Datum']) != 'NaT':                  
                    y = int(row['Datum'].strftime("%Y"))
                    if y != mainReport.year:
                        continue
                else:
                    continue
                rep['Typ'].append('Steuer')
                rep['Tid'].append(row['Tid'])
                rep['Beschreibung'].append(row['Beschreibung'])
                waehrung = row['Waehrung']
                rep['W&auml;hrung'].append(waehrung)
                dt = row['Datum'].strftime("%d.%m.%Y")
                rep['Datum'].append(dt)
                rep['Betrag'].append(round(float(row['Betrag']),2))
                if pd.isna(row['EURrate']):
                    mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltiges Datum',row['Tid'])
                    betrag_EUR = 0
                else:
                    betrag = float(row['Betrag'])
                    betrag_EUR = round(betrag * row['EURrate'],2)
                    reason = 'ED' if betrag>0 else 'AD'
                    mainReport.devisenKonten[waehrung].movement(row['Datum'],betrag,row['EURrate'],False,self,row['Tid'],reason,row['Kurs Basis'],reason)
                if row['Beschreibung'].find('DE Steuer') >= 0 or row['Beschreibung'].find('DE TAX') >= 0:
                    self.steuerinland += betrag_EUR
                else:
                    self.steuerausland += betrag_EUR
                rep['Betrag(EUR)'].append(betrag_EUR)  
        self.pdReport = pd.DataFrame(rep)
        
        self.ertrag = self.steuerinland+self.steuerausland

    def getHTML(self):
        htmls = None
        if self.steuerinland != None or self.steuerausland != None:
            (htmls,headline) = super().getHTML()       
        headline = '<h4><strong>Quellensteuer</strong></h4>'
        return (htmls,headline)

    def renditeDetails(self, rtype=None):
        return None

class dividendenReport(mainReport):

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = True
        self.devisenRelevant = False

    def createReport(self,name):
        self.name = 'Dividenden'
        self.createDetailedReport()
        
        
    def getSummaryText(self):
        return 'Dividenden'
        
    def renditeDetails(self, rtype=None):
        return None
        
class ausgleichszahlungReport(mainReport):

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = True
        self.devisenRelevant = True

    def createReport(self,name):
        self.name = name
        self.createDetailedReport()
        
    def getSummaryText(self):
        return 'Ausgleichszahlungen'
        
    def renditeDetails(self, rtype=None):
        return None


        
class gebuehrenReport(mainReport):

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = False
        self.devisenRelevant = True

    def getHTML(self):
        (htmls,headline) = super().getHTML()       
        headline = '<h4><strong>Sonstige Geb&uuml;hren und Erstattungen</strong></h4>'
        return (htmls,headline)

    def getSummaryText(self):
        return 'Sonstige Geb&uuml;hren'

class sollzinsenReport(mainReport):

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = False 
        
        
        self.devisenRelevant = True        

    def getHTML(self):
        (htmls,headline) = super().getHTML()       
        headline = '<h4><strong>Soll-Zinsen</strong></h4>'
        return (htmls,headline)

    def renditeDetails(self, rtype=None):
        return None

class habenzinsenReport(mainReport):

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = True
        self.devisenRelevant = False

    def getHTML(self):
        (htmls,headline) = super().getHTML()       
        headline = '<h4><strong>Haben-Zinsen</strong></h4>'
        return (htmls,headline)

    def renditeDetails(self, rtype=None):
        return None

class wertpapierleihzinsReport(mainReport):

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = False
        self.devisenRelevant = False

    def getHTML(self):
        (htmls,headline) = super().getHTML()       
        headline = '<h4><strong>Wertpapier Verleihzinsen</strong></h4>'
        return (htmls,headline)

    def getSummaryText(self):
        return 'Wertpapier Verleihzinsen'

    def renditeDetails(self, rtype=None):
        return None

class wertloseAusbuchungen(mainReport):

    EUR_LOSS_TOLERANCE = 0.01

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = False
        self.devisenRelevant = False

    def getHTML(self):
        return (None,None)

    def getSummaryText(self):
        return ''

    @staticmethod
    def _lossIsRepresented(reported_loss, existing_losses):
        
        tolerance_cents = round(wertloseAusbuchungen.EUR_LOSS_TOLERANCE * 100)
        target_cents = round(abs(reported_loss) * 100)
        reachable = {0}
        for loss in existing_losses:
            loss_cents = round(abs(loss) * 100)
            if loss_cents == 0:
                continue
            reachable |= {
                value + loss_cents
                for value in reachable
                if value + loss_cents <= target_cents + tolerance_cents
            }
            if any(abs(value - target_cents) <= tolerance_cents for value in reachable):
                return True
        return any(abs(value - target_cents) <= tolerance_cents for value in reachable)

    def createDetailedReport(self):
        if self.name not in mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year]:
            return
        td = mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year][self.name]
        loss_list = []
        for index, row in td.iterrows():
            kategorie = row["Vermoegenswertkategorie"]
            if kategorie[:6] == "Gesamt":
                continue
            verlust = float(row["Realisiert L/T-Verlust"])
            symbol = row["Symbol"]
            if verlust < 0:
                loss_list.append({"Vermoegenswertkategorie":kategorie, "Symbol":symbol, "value":verlust})
        if len(loss_list) > 0:
            df_loss = pd.DataFrame(loss_list).groupby(
                ["Vermoegenswertkategorie", "Symbol"], as_index=False
            )["value"].sum()
            
            nta = []
            for _, v in df_loss.iterrows():
                existing_losses = []
                for _, row in mainReport.transactions.iterrows():                     
                    if row["Vermoegenswertkategorie"] == v["Vermoegenswertkategorie"] and row["Symbol"] == v["Symbol"]:
                        realGV = float(row["Realisierter G&V"]) * row["EURrate"]
                        if pd.notna(realGV) and realGV < 0:
                            existing_losses.append(realGV)
                found = self._lossIsRepresented(v["value"], existing_losses)
                if not found:
                    d = datetime.fromisoformat(f"{mainReport.year}-12-31 00:00:00")
                    ab = {"info_type": "Data",
                          "DataDiscriminator": "Order",
                          "Vermoegenswertkategorie": v["Vermoegenswertkategorie"],
                          "Waehrung": "EUR",
                          "Account": mainReport.aktivesKonto,
                          "Symbol": v["Symbol"],
                          "Datum/Zeit": d,
                          "Menge": -1,
                          "T.-Kurs": 0.0,
                          "Schlussk.": 0.0,
                          "Erloes": v["value"],
                          "Prov./Gebuehr": 0.0,
                          "Basis": v["value"],
                          "Realisierter G&V": v["value"],
                          "MTM-G&V": v["value"],
                          "Code": "C,Wertlos",
                          "Tid": mainReport.getFreeID(d),
                          "d10": np.nan,
                          "Provisionseink. EUR": np.nan,
                          "d13": np.nan,
                          "d14": np.nan,
                          "MTM in EUR" : np.nan,
                          "Datum": d.date(),
                          "Zeit": d.time(),
                          "split": None,
                          "EURrate": 1.0,
                          "Kurs Basis": "IB"}
                    nta.append(ab)
            if len(nta) > 0:
                print('sys: Wertlose Ausbuchungen enthalten')
                df_nta = pd.DataFrame(nta)
                if mainReport.transactions.empty:
                    mainReport.transactions = df_nta.reset_index(drop=True)
                else:
                    mainReport.transactions = pd.concat([mainReport.transactions, df_nta], ignore_index=True)
                    
        return None

    def renditeDetails(self, rtype=None):
        return None


class legende(mainReport):
    def __init__(self):
        super().__init__()
        self.ertragsRelevant = False
    
    def getHTML(self,id=0):
        dfs = mainReport.data.st.style.hide()\
                .apply(mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
        htmls = dfs.to_html().replace('<table ','<table class="table" ')
        headline = '<h5><strong>Aktien- und Optionen-Kennungen</strong></h5>'
        return (htmls,headline)

    def renditeDetails(self, rtype=None):
        return None

def getGesamtErtrag():
    return mainReport.gesamtertrag

def getTTWROR():
    return mainReport.ttwror

def getMainReport():
    return mainReport

def check_Excel_license(path, typ):
    
    msg = ""
    try:
        files = os.listdir(path)
    except OSError as e:
        return False, msg

    licensefile = None
    licensename = None

    
    for file in files:
        if file.lower().startswith("t4riexcelcoin"):
            _, ext = os.path.splitext(file)
            if ext.lower() == ".jpg":
                licensefile = os.path.join(path, file)
                licensename = file

    
    if licensefile is None:
        return False, msg

    
    try:
        with open(licensefile, "rb") as f:
            
            f.seek(112)
            binary_data = f.read(8)
    except OSError:
        return False, msg

    if len(binary_data) != 8:
        msg = f"Die Lizenzdatei {licensename} ist nicht gültig"
        return False, msg
    number = struct.unpack("<Q", binary_data)[0]

    
    
    
    
    
    n = (number - 36449718) // 3
    y = n // 10000 + 22
    c = (n % 10000) // 100
    m = (n % 100) - 17

    today = datetime.today()
    yt = int(today.strftime("%y"))  
    mt = int(today.strftime("%m"))

    
    if c != y + m - 9 + typ or m < 1 or m > 12 or y < 22 or abs(yt - y) > 1:
        msg = f"Die Lizenzdatei {licensename} ist nicht gültig"
        return False, msg

    if (mt > m and yt == y) or (yt > y):
        msg = f"Die Lizenzdatei {licensename} ist abgelaufen"
        return False, msg

    
    m_str = f"{m:02d}"
    msg = f"Die Lizenz {licensename} ist bis {m_str}.{y} gültig"
    return True, msg

      
def _is_eur_only_account(year_data):
    
    info = year_data.get('Kontoinformation', pd.DataFrame())
    if not {'Feldname', 'Feldwert'}.issubset(info.columns):
        return False
    base = info.loc[info['Feldname'] == 'Basiswaehrung', 'Feldwert']
    if base.empty or not base.eq('EUR').all():
        return False
    cash_data = year_data.get('Cash-Bericht', pd.DataFrame())
    if cash_data.empty or 'Waehrung' not in cash_data.columns:
        return False
    if not cash_data['Waehrung'].isin(['EUR', 'Basiswaehrungsuebersicht']).all():
        return False
    for frame in year_data.values():
        if not isinstance(frame, pd.DataFrame):
            continue
        if 'Vermoegenswertkategorie' in frame and frame['Vermoegenswertkategorie'].eq('Devisen').any():
            return False
        for column in frame.columns:
            if 'waehrung' in column.lower() and column != 'Waehrungsuebersicht':
                currencies = frame[column].dropna().astype(str).str.strip()
                if not currencies.isin(['', 'EUR', 'Basiswaehrungsuebersicht']).all():
                    return False
            
            if column.startswith('Provisionseink.') and column != 'Provisionseink. EUR':
                amounts = pd.to_numeric(frame[column].replace('', '0'), errors='coerce')
                if not amounts.eq(0).all():
                    return False
    return True


def _get_forex_data(account_data, konto, year, report_year):
    if 'Forex-G&V-Details' in account_data[year]:
        return account_data[year]['Forex-G&V-Details']
    if year == report_year:
        
        if not all(_is_eur_only_account(sections)
                   for y, sections in account_data.items() if y <= report_year):
            raise ValueError(
                'cuserr: Forex-G&amp;V-Details sind nicht in den CSV-Daten %d '
                'fuer Konto %s enthalten, bitte beachte die Erstellungshinweise.'
                % (year, konto))
    return pd.DataFrame()


def _jahresberichte():
    
    return {'Uebersicht  zur realisierten und unrealisierten Performance': wertloseAusbuchungen(),
            'Cash-Bericht': cash(), 'Aktien': stockReport(), 'Optionen': optionReport(),
            'Futures': futuresReport(), 'Anleihen': anleihenReport(),
            'US-Schatzanweisung': usschatzanweisungReport(), 'Treasury Bills': treasuryBillsReport(),
            'Optionsscheine': optionsscheineReport(), 'CFDs': cfdReport(), 'Forex-CFDs': forexcfdReport(),
            'Legende': legende(), 'Dividenden': dividendenReport(),
            'Ausgleichszahlungen': ausgleichszahlungReport(), 'Broker-Sollzinsen': sollzinsenReport(),
            'Broker-Habenzinsen': habenzinsenReport(), 'Verleihzinsen': wertpapierleihzinsReport(),
            'Quellensteuer': quellensteuerReport(), 'Sonstige Gebuehren': gebuehrenReport(),
            'Devisen': devisenReport()}


def _berechne_kontojahr(konto, year):
    years = mainReport.data.ibb[konto]
    mainReport.aktivesKonto = konto
    mainReport.years = sorted(y for y in years if y <= year)
    reports = _jahresberichte()
    mainReport.reports = reports
    mainReport.devisen = reports['Devisen']
    for y in mainReport.years:
        sections = years[y]
        mainReport.gvdata = _get_forex_data(years, konto, y, year)
        if 'Verleihzinsen' in sections and (
                'Broker-Habenzinsen' not in sections or sections['Broker-Habenzinsen'].empty):
            reports['Verleihzinsen'].ertragsRelevant = True
            reports['Verleihzinsen'].devisenRelevant = True
        if 'Transaktionen' in sections:
            mainReport.transactions = mainReport.checkTransactions(sections['Transaktionen'])
        mainReport.hcode = sections.get('hcode')
        for name, result in reports.items():
            if y < year:
                result.prepareReport(y)
            else:
                result.createReport(name)
                result.consistCheck()
    return reports


def _cash_anker(sections):
    cash_report = sections.get('Cash-Bericht', pd.DataFrame())
    if not {'Waehrung', 'Waehrungsuebersicht', 'Gesamt', 'info_type'}.issubset(cash_report):
        return {}
    rows = cash_report[cash_report['info_type'] == 'Data']
    anchors = {}
    for currency, bank in rows.groupby('Waehrung'):
        if not isinstance(currency, str) or len(currency) != 3 or currency == 'EUR':
            continue
        start = bank.loc[bank['Waehrungsuebersicht'] == 'Anfangsbarsaldo', 'Gesamt']
        end = bank.loc[bank['Waehrungsuebersicht'] == 'Endbarsaldo', 'Gesamt']
        if len(start) == len(end) == 1:
            values = pd.to_numeric(pd.concat((start, end)), errors='coerce')
            if np.isfinite(values).all():
                anchors[currency] = tuple(float(value) for value in values)
    return anchors


def _saldo_passt(wert, saldo):
    return abs(wert - saldo) <= max(1.0, abs(saldo) * 0.001) + 1e-8


def _kontoperiode(data, konto, year):
    spans = getattr(data, 'kontoZeitraeume', {}).get((konto, year), ())
    return spans[0] if len(spans) == 1 else None


def _folgt_auf(data, konto, previous, current):
    first = _kontoperiode(data, konto, previous)
    second = _kontoperiode(data, konto, current)
    
    return (current == previous + 1 and first is not None and second is not None
            and 1 <= (second[0] - first[1]).days <= 7)


def _devisen_uebergang(previous, old_anchors, new_anchors, consecutive):
    carry = {}
    status = {}
    for currency in sorted(previous.keys() | old_anchors.keys() | new_anchors.keys()):
        ledger = previous.get(currency)
        before = old_anchors[currency][1] if currency in old_anchors else None
        after = new_anchors[currency][0] if currency in new_anchors else None
        amount = ledger.saldo if ledger is not None else None
        if not consecutive:
            mode, reason = 'Neustart', 'Zeitraumlücke oder Überlappung'
        elif before is None or after is None or ledger is None:
            mode, reason = 'Neustart', 'Cash-Anker fehlt'
        elif not (_saldo_passt(amount, before) and _saldo_passt(amount, after)
                  and _saldo_passt(before, after)):
            mode, reason = 'Neustart', 'Cash-Abgleich außerhalb der Toleranz'
        else:
            mode, reason = 'Kette', 'Null-/Sollsaldo' if before <= 0 else 'beide Cash-Anker bestätigt'
            carry[currency] = DevisenBestand((), -before) if before <= 0 < amount else ledger
        status[currency] = (mode, reason, amount, before, after)
    return carry, status


def _devisenkette(data, konto, year):
    account_data = data.ibb[konto]
    periods = getattr(data, 'kontoZeitraeume', {})
    prior_years = sorted(y for y in account_data if y < year and (konto, y) in periods)
    if not prior_years:
        return {}, {}, None
    years = [*prior_years, year]
    anchors = {y: _cash_anker(account_data[y]) for y in years}
    through = {}
    protocol = {}
    previous = None
    cutoff = None
    carry = {}
    
    
    for old, following in reversed(list(zip(years, years[1:]))):
        ends = anchors[old]
        if ends and all(end <= 0 for _, end in ends.values()) and _folgt_auf(data, konto, old, following):
            previous = old
            cutoff = following
            through = {w: DevisenBestand((), -end) for w, (_, end) in ends.items()}
            prior_years = [y for y in prior_years if y >= following]
            break
    historical = copy(data)
    historical.statistic = copy(data.statistic)
    historical.statistic.activate(False)
    historical.statistic.setCommunityCheck(False)
    mainReport.data = historical
    try:
        for current in [*prior_years, year]:
            if previous is not None:
                carry, protocol[current] = _devisen_uebergang(
                    through, anchors[previous], anchors[current], _folgt_auf(data, konto, previous, current))
                if current == cutoff:
                    for w in carry:
                        mode, _, *balances = protocol[current][w]
                        protocol[current][w] = (mode, 'Start ab Cash-Null-/Sollsaldo', *balances)
            if current == year:
                break
            try:
                mainReport.g_resetKonto()
                mainReport.vorjahreslauf = True
                mainReport.year = current
                mainReport.devisenVortraege = carry
                historical.defaultyear = current
                historical.yearinfo = dict(data.yearinfo)
                if period := _kontoperiode(data, konto, current):
                    historical.yearinfo[current] = {'startdt': period[0], 'enddt': period[1]}
                
                historical.ibb = {konto: {y: {key: value.copy() if isinstance(value, pd.DataFrame) else value
                                                for key, value in sections.items()}
                                          for y, sections in account_data.items() if y <= current}}
                _berechne_kontojahr(konto, current)
            except Exception as error:
                logging.getLogger(__name__).warning(
                    'Devisenkette: Vorjahreslauf %s abgebrochen (%s), Jahresverfahren für %s',
                    current, type(error).__name__, year)
                return {}, protocol, current
            through = {w: ledger.schlussbestand for w, ledger in mainReport.devisenKonten.items()
                       if w in anchors[current] and ledger.schlussbestand is not None}
            for w in mainReport.devisenKonten.keys() - {'EUR'}:
                if previous is not None:
                    protocol[current].setdefault(w, ('Neustart', 'Cash-Anker fehlt', None, None, None))
            previous = current
        return carry, protocol, None
    finally:
        mainReport.data = data
        mainReport.year = year
        mainReport.g_resetKonto()


def createReport(id,year,**kwargs):
    mainReport.g_init()
    fuDisable=False
    ppReport='no'
    ppErtragsWechsel=True
    statistic = 'no'
    xlsrep = 'no'
    maintenance = False
    for key, value in kwargs.items():
        if key=='ppReport':
            ppReport=value
        elif key=='ppErtragsWechsel':
            ppErtragsWechsel=value
        elif key=='fuDisable':
            fuDisable=value
        elif key=='statistic':
            statistic=value
        elif key=='xlsReport':
            xlsrep=value
        elif key=='maintenance':
            maintenance=value is True or str(value).lower() in ['yes','true','1']
    print('sys: ppreport', ppReport)
    if year == None:
        raise ValueError('syserr: Report Jahr ist nicht definiert')
    mainReport.year=year
    mainReport.data = csvData.csvData(id,year,version,mainReport)
    mainReport.data.readData()            
    mainReport.data.readAbr()
    if maintenance:
        print('sys: starting maintenance' )
        splits.maintenanceSecurityTypes()
    mainReport.data.statistic.activate(statistic != 'no')
    data = mainReport.data
    konten = [konto for konto, years in data.ibb.items() if year in years]
    if not konten:
        raise ValueError('cuserr: Report Jahr ist nicht in CSV enthalten')
    data.kontoIDs = konten
    mainReport.kontoReports = {}
    mainReport.berichtswerte = {}
    mainReport.devisenAbgleiche = {}
    mainReport.devisenKettenprotokoll = {}
    for konto in konten:
        mainReport.g_resetKonto()
        carry, protocol, failed_year = _devisenkette(data, konto, year)
        mainReport.devisenVortraege = carry
        mainReport.multikonto = len(konten) > 1
        mainReport.aktivesKonto = konto
        for (owner, booking_year, currency), removed in mainReport.data.dividendenDubletten.items():
            if owner == konto and booking_year == year:
                mainReport.setCustomerInfo(
                    f'Doppelte Dividenden und Dividendenersatz: {removed["anzahl"]} Buchung(en) '
                    f'&uuml;ber {removed["summe"]:.2f} {currency} wurden entfernt.', '')
        if count := mainReport.data.periodenHinweise[konto, year]:
            mainReport.setCustomerInfo(
                f'{count} jahres&uuml;bergreifende Buchung(en) ohne eindeutiges Cash-Datum. '
                'Die Zuordnung folgt dem bisherigen Buchungsdatum.', '')
        elif any(owner == konto and booking_year < year and count for (owner, booking_year), count
                 in mainReport.data.periodenHinweise.items()):
            mainReport.setCustomerInfo(
                'In eingelesenen Vorjahren gibt es jahres&uuml;bergreifende Buchungen ohne eindeutiges Cash-Datum. '
                'Die Zuordnung folgt dem bisherigen Buchungsdatum.', '')
        try:
            reports = _berechne_kontojahr(konto, year)
        finally:
            mainReport.devisenVortraege = {}
        mainReport.kontoReports[konto] = reports
        if protocol or failed_year is not None:
            status = protocol.setdefault(year, {})
            for w in mainReport.devisenKonten.keys() - {'EUR'}:
                if failed_year is not None:
                    status[w] = ('Rückfall', f'Vorjahreslauf {failed_year} fehlgeschlagen', None, None, None)
                else:
                    status.setdefault(w, ('Neustart', 'Cash-Anker fehlt', None, None, None))
        mainReport.devisenKettenprotokoll[konto] = protocol
        if failed_year is not None and round(reports['Devisen'].ertragUnbekannt, 2):
            mainReport.setCustomerInfo(
                'Der Devisenvortrag konnte nach einem Fehler im Vorjahreslauf nicht ermittelt werden. '
                'Der Anfangsbestand ist im Jahresverfahren ausgewertet. Bitte pr&uuml;fen Sie Id 183.', '')
        if xlsrep == 'no':
            ok, msg = check_Excel_license(mainReport.data.csvPath,11)
            if ok:
                xlsrep = 'yes'
            if len(msg) > 0:
                mainReport.setCustomerInfo(msg,"")
        htmReport = htmlReport.htmlReport()
        htmReport.reports = reports
        htmReport.year = mainReport.year
        htmReport.statistic = mainReport.data.statistic
        htmReport.createReport(fuDisable)
        mainReport.berichtswerte[konto] = htmReport.berichtswerte
        mainReport.devisenAbgleiche[konto] = {
            currency: ledger.cashAbgleich for currency, ledger in mainReport.devisenKonten.items()
            if ledger.cashAbgleich is not None
        }
        if ppReport != 'no':
            print('sys: creating ppReport')
            portperf.createPortPerfReport(reports,ppReport,ppErtragsWechsel)
        if statistic != 'no':
            mainReport.data.statistic.setStatistik(mainReport,statistic)
            mainReport.data.statistic.save()
        if xlsrep != 'no':
            print('sys: creating xlsReport')
            xlsr = xlsReport.xlsReport(mainReport.data.reportPath,mainReport.data.timestamp,mainReport)
            xlsr.reports = reports
            xlsr.createReport()
    mainReport.data.setReady()  
