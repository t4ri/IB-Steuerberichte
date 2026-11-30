import csvData
import pandas as pd
import numpy as np
from datetime import date, datetime, timedelta
from mainreport import mainReport
from option import optionReport
from futures import futuresReport
from securities import stockReport, anleihenReport, usschatzanweisungReport, optionsscheineReport, cfdReport, forexcfdReport, treasuryBillsReport
from devisen import devisenReport
import portperf
import htmlReport


version = '1.7.0'

class cash(mainReport):
    def __init__(self):
        super().__init__()
        self.ertragsRelevant = False
        self.devisenRelevant = False
        self.prepared = False
    
    def createDetailedReport(self):
        if self.name not in mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year] or self.prepared:
            return
        td = mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year][self.name]
        self.prepared = True
        waehrung = None
        anfangssaldo = None
        endsaldo = None
        for index, row in td.iterrows():
            if row['Waehrungsuebersicht'] == "Anfangsbarsaldo" and row['Waehrung'] != "Basiswaehrungsuebersicht":
                waehrung = row['Waehrung']
                anfangssaldo = float(row['Gesamt'])
            elif row['Waehrungsuebersicht'] == "Endbarsaldo" and row['Waehrung'] == waehrung and anfangssaldo != None:
                endsaldo = float(row['Gesamt'])
                mainReport.setDevise(waehrung,anfangssaldo,endsaldo)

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


def createReport(id,year,**kwargs):
    mainReport.g_init()
    fuDisable=False
    ppReport='no'
    ppErtragsWechsel=True
    statistic = 'no'
    xlsrep = 'no'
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
    if xlsrep not in ('no', 'yes'):
        raise ValueError('cuserr: Für die Excel-Ausgabe ist nur yes oder no zulässig.')
    print('sys: ppreport', ppReport)
    if year == None:
        raise ValueError('syserr: Report Jahr ist nicht definiert')
    mainReport.year=year
    mainReport.data = csvData.csvData(id,year,version,mainReport)
    mainReport.data.readData()            
    mainReport.data.readAbr()
    mainReport.data.statistic.activate(statistic != 'no')
    konten = list(mainReport.data.ibb.keys())
    for konto in konten:
        if len(konten)>1:
            print('sys: konto',konto)
            mainReport.g_resetKonto()
            mainReport.multikonto = True
        years = list(mainReport.data.ibb[konto].keys())
        years.sort()
        mainReport.years=years
        print('sys:',year,'years',years)    
        if year not in years:
            raise ValueError('cuserr: Report Jahr ist nicht in CSV enthalten')
        reports = {'Uebersicht  zur realisierten und unrealisierten Performance' : wertloseAusbuchungen(),
                   'Cash-Bericht' : cash(), 'Aktien' : stockReport(), 'Optionen' : optionReport(), 'Futures' : futuresReport(), 
                   'Anleihen' : anleihenReport(), 'US-Schatzanweisung' : usschatzanweisungReport(), 
                   'Treasury Bills' : treasuryBillsReport(), 
                   'Optionsscheine' : optionsscheineReport(), 'CFDs' : cfdReport(), 'Forex-CFDs' : forexcfdReport(),                    
                   'Legende' : legende(), 'Dividenden' : dividendenReport(), 'Ausgleichszahlungen' : ausgleichszahlungReport(),
                   'Broker-Sollzinsen' : sollzinsenReport(), 'Broker-Habenzinsen' : habenzinsenReport(), 
                   'Verleihzinsen' : wertpapierleihzinsReport(), 
                   'Quellensteuer' : quellensteuerReport(), 'Sonstige Gebuehren' : gebuehrenReport(), 'Devisen' : devisenReport() }    
        mainReport.aktivesKonto = konto
        for y in years:
            mainReport.gvdata = _get_forex_data(mainReport.data.ibb[konto], konto, y, year)
            if ('Verleihzinsen' in mainReport.data.ibb[konto][y] and 'Broker-Habenzinsen' not in mainReport.data.ibb[konto][y]) or \
               ('Verleihzinsen' in mainReport.data.ibb[konto][y] and mainReport.data.ibb[konto][y]['Broker-Habenzinsen'].empty): 
                print('sys: set Verleihzinsen ertragsRelevant')
                reports['Verleihzinsen'].ertragsRelevant = True
                reports['Verleihzinsen'].devisenRelevant = True     
            if 'Transaktionen' in mainReport.data.ibb[konto][y]: 
                ta = mainReport.data.ibb[konto][y]['Transaktionen']                
                ta = mainReport.checkTransactions(ta)
                mainReport.transactions = ta
            if 'hcode' in mainReport.data.ibb[konto][y]:
                mainReport.hcode = mainReport.data.ibb[konto][y]['hcode']
            else:
                mainReport.hcode = None
            mainReport.devisen = reports['Devisen']
            mainReport.reports = reports
            if y < mainReport.year:
                for r in reports:
                    reports[r].prepareReport(y)
            elif y == mainReport.year:
                for r in reports:
                    reports[r].createReport(r)
                    reports[r].consistCheck()
            else:
                break
        htmReport = htmlReport.htmlReport()
        htmReport.reports = reports
        htmReport.year = mainReport.year
        htmReport.statistic = mainReport.data.statistic
        htmReport.createReport(fuDisable)
        if ppReport != 'no':
            print('sys: creating ppReport')
            portperf.createPortPerfReport(reports,ppReport,ppErtragsWechsel)
        if xlsrep == 'yes':
            from xlsReport import write_transactions

            write_transactions(mainReport, reports)
        if statistic != 'no':
            mainReport.data.statistic.setStatistik(mainReport,statistic)
            mainReport.data.statistic.save()
    mainReport.data.setReady()
