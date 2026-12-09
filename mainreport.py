import pandas as pd
import numpy as np
import copy as cp
import re
import html
import calendar
import logging
from collections import deque
from dataclasses import dataclass
from math import fsum
from datetime import date, datetime, timedelta
import currency

supportedTransactions = ['Aktien- und Indexoptionen','Aktien','Devisen','Optionen auf Futures','Anleihen','US-Schatzanweisung','Futures','Optionsscheine','CFDs','Forex-CFDs','Treasury Bills']
planned = []



dbgTidS = "__None__"

dbgTidE = "__None__"


FRIST_INNERHALB = 'innerhalb'
FRIST_AUSSERHALB = 'außerhalb'
FRIST_UNBEKANNT = 'unbekannt'
FRIST_SPALTEN = {FRIST_INNERHALB: 'win_innerhalb',
                 FRIST_AUSSERHALB: 'win_ausserhalb',
                 FRIST_UNBEKANNT: 'win_unbekannt'}
VORTRAGSKORREKTUR = 'Vortragskorrektur'


def _alsDatum(d):
    
    if isinstance(d, datetime) or hasattr(d, 'to_pydatetime'):
        return d.date()
    return d


def jahresfrist_ende(erwerb):
    
    erwerb = _alsDatum(erwerb)
    y = erwerb.year + 1
    tag = min(erwerb.day, calendar.monthrange(y, erwerb.month)[1])
    return date(y, erwerb.month, tag)


def fristStatus(erwerb, verwendung, anfangsbestand=False):
    if anfangsbestand or erwerb is None:
        return FRIST_UNBEKANNT
    return FRIST_INNERHALB if _alsDatum(verwendung) <= jahresfrist_ende(erwerb) else FRIST_AUSSERHALB


def haltetage(erwerb, verwendung):
    if erwerb is None:
        return None
    return (_alsDatum(verwendung) - _alsDatum(erwerb)).days


@dataclass(frozen=True)
class DevisenBestand:
    restposten: tuple[tuple[date | None, float, float], ...]
    kredit: float

    @property
    def saldo(self):
        return fsum(menge for _, menge, _ in self.restposten) - self.kredit


class devisenKonto:
  
    def __init__(self,startdat, enddat, waehrung,startsaldo=None,endsaldo=None, vortrag=None):
        
        self.booking = []
        self.currency = currency.currency(waehrung)
        if not self.currency.supported:
            mainReport.setCustomerInfo('Die W&auml;hrung '+waehrung+' wird nicht unterst&uuml;tzt ','')
        self.name = 'konto'+waehrung
        self.waehrung = waehrung
        self.devisenRelevant = waehrung != 'EUR'
        self.start = startdat
        self.end = enddat
        self.StartSaldo = startsaldo
        self.EndSaldo = endsaldo
        self.vortrag = vortrag
        self.schlussbestand = None
        self.dfdescr = None
        self.gesamtertrag = 0.0
        self.tidmovecheck = []
        if self.StartSaldo == None:
            initSaldo = 0.0
        else:
            initSaldo = round(startsaldo,2)
        eroeffnung = date(startdat.year, 1, 1) if vortrag is not None else startdat
        self.startId = mainReport.getFreeID(eroeffnung)
        self.movement(eroeffnung, initSaldo, None, False, self, self.startId, 'KS', None, 'EURDevisen')
        self.endbestand = None
        self.cashAbgleich = None

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.waehrung},{self.StartSaldo})"

    def changeSaldo(self,startsaldo,endsaldo):
        if not self.currency.supported:
            return
        if self.StartSaldo != None:
            raise ValueError('syserr: todo, startsaldo is set to ',self.StartSaldo,startsaldo)
        self.StartSaldo = round(startsaldo,2)
        self.EndSaldo = endsaldo
        (dat,devisen,eurrate,ref,tid,reason,kursbasis) = self.booking[0]
        if tid != self.startId:
            raise ValueError('syserr: todo start kurs')
        self.booking[0] = (dat,startsaldo,eurrate,ref,tid,reason,kursbasis)
                
    def movement(self,dat,betrag,eurrate,eur,ref,tid,reason,kursbasis,code):
        if not self.currency.supported:
            return
        if betrag == 0 and len(self.booking)>0: 
            return            
        if eurrate == None:
            eurrate = self.currency.getEURRate(dat)
            kursbasis = 'EZB'
        if eur:
            devisen = betrag/eurrate 
        else:
            devisen = betrag
        if tid >= dbgTidS and tid <= dbgTidE:
            print("move",tid,dat,reason,code,ref)
        
        if tid not in self.tidmovecheck:
            self.tidmovecheck.append(tid)
        elif code != "RE" and code.find("EUR") < 0:
            raise ValueError('syserr: todo twice id ' + tid + ' ' + code)
        self.booking.append((dat,devisen,eurrate,ref,tid,reason,kursbasis))

    def secmovement(self,dat,devisen,eur,ref,tid,reason,kbase,code):
        if devisen == 0:
            return
        self.movement(dat,devisen,eur/devisen,False,ref,tid,reason,kbase,code)

    def EURinDevisen(self,dat,eur,eurrate,ref,tid,reason,kbase): 
        self.movement(dat,eur*-1,eurrate,True,ref,tid,reason,kbase,'EURDevisen')

    def DeviseninEUR(self,dat,devisen,eurrate,ref,tid,reason,kbase): 
        self.movement(dat,devisen,eurrate,False,ref,tid,reason,kbase,'DevisenEUR')

    def getEURRate(self,datum):
        return self.currency.getEURRate(datum)
    
    def getBase(self):
        if not self.currency.supported:
            return

        if self.StartSaldo is None:
            saldo = minimum = 0.0
            for units in self.dfbase[self.waehrung].iloc[1:]:
                saldo += units
                minimum = min(minimum, saldo)
            self.dfbase.at[0, self.waehrung] = -minimum
            abschluss = pd.DataFrame.from_records(
                [(self.end, minimum-saldo, self.getEURRate(self.end), self,
                  mainReport.getFreeID(self.start), 'VE', 'EZB', None, None, 0.0)],
                columns=['Datum', self.waehrung, 'EURrate', 'ref', 'Tid', 'Anlass',
                         'Kurs Basis', 'base', 'used', 'win'])
            self.dfbase = pd.concat([self.dfbase, abschluss], ignore_index=True)

        for column in FRIST_SPALTEN.values():
            self.dfbase[column] = 0.0
        
        
        tolerance = 1e-8
        lots = deque()
        debt = 0.0
        history = []
        for index, row in self.dfbase.iterrows():
            day, tid, reason = row['Datum'], row['Tid'], row['Anlass']
            rate = row['EURrate']
            units = row[self.waehrung]
            if reason == 'KS' and self.vortrag is not None:
                debt = self.vortrag.kredit
                for bought, amount, cost_rate in self.vortrag.restposten:
                    lot_id = mainReport.getFreeID(day)
                    lots.append((index, amount, cost_rate, bought, lot_id))
                    cost = -amount * cost_rate
                    history.append((index, amount, cost_rate, bought or day, amount, cost, cost,
                                    0.0, cost_rate, lot_id, 'KS', None, ''))
                if debt > tolerance:
                    cost = debt * rate
                    history.append((index, 0.0, rate, day, debt, cost, cost, 0.0, rate, tid,
                                    'CA', 0, FRIST_INNERHALB))
                if not lots and not debt:
                    history.append((index, 0.0, rate, day, 0.0, 0.0, 0.0, 0.0, rate, tid, 'KS', None, ''))
                continue

            if units >= 0:
                paid = min(debt, units)
                debt -= paid
                units -= paid
                if paid > tolerance:
                    used_id = mainReport.getFreeID(day)
                    eur = paid * rate
                    history.append((index, 0.0, rate, day, -paid, eur, eur, 0.0,
                                    rate, used_id, 'CT', 0, FRIST_INNERHALB))
                if units > tolerance:
                    bought = None if reason in ('KS', VORTRAGSKORREKTUR) else day
                    lots.append((index, units, rate, bought, tid))
                if units > tolerance or reason == 'KS':
                    eur = -units * rate
                    history.append((index, units, rate, day, units, eur, eur, 0.0,
                                    rate, tid, reason, None, ''))
                continue

            pending = -units
            used = []
            gains = {status: 0.0 for status in FRIST_SPALTEN}
            while pending > tolerance and lots:
                origin, available, cost_rate, bought, lot_id = lots[0]
                taken = min(pending, available)
                pending -= taken
                available -= taken
                if available > tolerance:
                    lots[0] = (origin, available, cost_rate, bought, lot_id)
                else:
                    lots.popleft()
                cost, proceeds = taken * cost_rate, taken * rate
                opening = bought is None or reason == VORTRAGSKORREKTUR
                status = fristStatus(bought, day, opening)
                gain = proceeds - cost
                gains[status] += gain
                used_id = mainReport.getFreeID(day)
                history.append((origin, available, cost_rate, day, -taken, cost, proceeds, gain,
                                rate, used_id, reason, None if opening else haltetage(bought, day), status))
                used.append((origin, bought or self.dfbase.at[origin, 'Datum'],
                             -taken, cost_rate, cost, gain, used_id))
            if pending > tolerance:
                debt += pending
                cost = pending * rate
                used_id = mainReport.getFreeID(day)
                history.append((index, 0.0, rate, day, pending, cost, cost, 0.0,
                                rate, used_id, 'CA', 0, FRIST_INNERHALB))
                used.append((index, day, pending, rate, cost, 0.0, used_id))
            self.dfbase.at[index, 'win'] = fsum(gains.values())
            for status, column in FRIST_SPALTEN.items():
                self.dfbase.at[index, column] = gains[status]
            self.dfbase.at[index, 'used'] = used

        last_base = list(lots)
        self.dfbase.at[self.dfbase.index[-1], 'base'] = last_base
        self.schlussbestand = DevisenBestand(tuple((day, units, rate)
                                                  for _, units, rate, day, _ in last_base), debt)
        self.endbestand = self.schlussbestand.saldo
        self.cashAbgleich = (None if self.waehrung == 'EUR' or self.EndSaldo is None
                             else abs(self.endbestand - self.EndSaldo) <= 1.0 + tolerance)
        if self.cashAbgleich is False:
            logging.getLogger(__name__).warning(
                'Devisen-FIFO %s (%s): Endbestand %.2f, Endbarsaldo %.2f',
                self.waehrung, self.end.year, self.endbestand, self.EndSaldo)
        self.dffifobase = pd.DataFrame.from_records(
            history, columns=['id', 'Saldo '+self.waehrung, 'EURrate S', 'Datum', self.waehrung+' S',
                              'EURS', 'EURE', 'Ertrag EUR', 'EURrate E', 'Tid', 'Anlass',
                              'Haltetage', 'Jahresfrist'])

    def setdataframe(self):
        if not self.currency.supported:
            return
        
        self.dfbase = pd.DataFrame.from_records(self.booking, columns=['Datum',self.waehrung,'EURrate','ref','Tid','Anlass','Kurs Basis'])
        self.dfbase = self.dfbase.sort_values(by=['Datum', 'Tid'], kind='stable')
        opening = self.dfbase['Tid'] == self.startId
        self.dfbase = pd.concat((self.dfbase[opening], self.dfbase[~opening]), ignore_index=True)
        self.dfbase['base'] = None 
        self.dfbase['used'] = None 
        self.dfbase['win'] = 0.0
        if self.vortrag is not None:
            self.dfbase[self.waehrung] = self.dfbase[self.waehrung].astype(float)
            day = self.dfbase.at[0, 'Datum']
            rate = self.dfbase.at[0, 'EURrate']
            self.dfbase.at[0, self.waehrung] = self.vortrag.saldo
            difference = self.StartSaldo - self.vortrag.saldo
            if abs(difference) > 1e-8:
                row = (day, difference, rate, self, mainReport.getFreeID(day),
                       VORTRAGSKORREKTUR, 'EZB', None, None, 0.0)
                correction = pd.DataFrame.from_records([row], columns=self.dfbase.columns)
                self.dfbase = pd.concat((self.dfbase.iloc[:1], correction, self.dfbase.iloc[1:]), ignore_index=True)
        self.getBase()
        


class mainReport:

    def g_init():        
        mainReport.data = None
        mainReport.year = None
        mainReport.g_resetKonto()
        mainReport.gesamtertrag = None
        mainReport.ttwror = None

    def g_resetKonto():        
        mainReport.gvdata = None
        mainReport.transactions = pd.DataFrame()
        mainReport.devisen = None
        mainReport.cusInfo = {}
        mainReport.codes = []
        mainReport.fid = {}
        mainReport.devisenKonten = {}
        mainReport.devisenVortraege = {}
        mainReport.vorjahreslauf = False
        mainReport.reflist = []
        mainReport.waehrungen = {}
        mainReport.multikonto = False

    def __init__(self):
        self.ertrag = None
        self.pdReport = pd.DataFrame()
        self.transactions = pd.DataFrame()
        self.transactionsdetailed = pd.DataFrame()
        self.name = None
        self.ertragsRelevant = False
        self.devisenRelevant = False
        self.Termingeschaeft = False
        self.devisenErtrag = 'ea'
        self.precision = 2
        self.rendite = None
        self.aktivesKonto = None
        
        self.devisenInnerhalb = {}

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.ertrag})"

    def createDetailedReport(self):
        raise ValueError('syserr: todo')

    def prepareReport(self,year):
        return

    def createReport(self,name):
        
        self.name = name
        self.createDetailedReport()

    def calcErtrag(self):
        return

    def ertragsText(self):
        return ""

    def calcRendite(self, rtype=None):
        return

    def getFreeID(dat):
        if dat == 0:
            index = 0
        else:
            index = dat.year
        if index in mainReport.fid:
            mainReport.fid[index] += 1  
        else:
            mainReport.fid[index] = 1
        if mainReport.fid[index] > 99999:
            raise ValueError('cuserr: Die maximale Anzahl von 100.000 Transaktion pro Jahr ist &uuml;berschritten')
        if dat == 0:
            return "U00{:05d}".format(mainReport.fid[index])
        else:
            return "U{:02d}{:05d}".format(dat.year%100,mainReport.fid[index])

    def checkTransactions(transactions):
        kategories = []
        for index, row in transactions.iterrows():
            
            if row['info_type'] == 'Data': 
                k = row['Vermoegenswertkategorie']
                if 'DataDiscriminator' in row and row['DataDiscriminator'] == 'Order':
                    if k not in kategories:
                        kategories.append(k) 
        for k in kategories:
            if k not in supportedTransactions and k not in planned:
                print('sys: new category',k)
            if k not in supportedTransactions:
                mainReport.setCustomerInfo(k+' werden noch nicht unterst&uuml;tzt ','')
        return mainReport.convertEUR(transactions)

    
    def getInfo(self,tid):
        if self.ertrag == None:
            return ''
        info = self.pdReport[self.pdReport['Tid'] == tid]
        if info.index.size == 0:
            return ''
        if 'Menge' in info:
            if info['Menge'].values[0]>0:
                return self.name+' Kauf '+info['Symbol'].values[0]
            return self.name+' Verkauf '+info['Symbol'].values[0]
        else:
            return self.getSummaryText() + " " + info['Beschreibung'].values[0][:12]+'...'

    def formAlternate(s,props):
        a = np.array([True,False]*len(s))
        a = a[:len(s)]
        return np.where(a, props, '')

    def getEURRate(waehrung,datum):
        if waehrung in mainReport.devisenKonten:
            return mainReport.devisenKonten[waehrung].getEURRate(datum)
        else:
            raise ValueError('syserr: Waehrung %s nicht gefunden'%waehrung)

    def setDevise(waehrung, anfangssaldo=None, endsaldo=None):
        if waehrung not in mainReport.devisenKonten:
            (startdt,enddt) = mainReport.data.startenddt()
            vortrag = getattr(mainReport, 'devisenVortraege', {}).get(waehrung)
            if vortrag is None:
                mainReport.devisenKonten[waehrung] = devisenKonto(startdt,enddt,waehrung,anfangssaldo,endsaldo)
            else:
                mainReport.devisenKonten[waehrung] = devisenKonto(startdt,enddt,waehrung,anfangssaldo,endsaldo,vortrag)
        elif anfangssaldo != None:
            konto = mainReport.devisenKonten[waehrung]
            konto.changeSaldo(anfangssaldo, endsaldo)
        
            
    def recalcSum(self):
        self.ertrag = 0
        for index, row in self.pdReport.iterrows():
            ertrag = row['Gesamt Ertrag (EUR)']
            self.ertrag += ertrag
        
    def convertEUR(transactions):
        cols = list(transactions.columns)
        if 'EURrate' in cols:
            return transactions
        if 'Waehrung' not in cols or 'info_type' not in cols or 'Datum' not in cols:
            raise ValueError('todo: unbekannter Inhalt')
        for index, row in transactions.iterrows():
            if row['info_type'] == 'Data':
                waehrung = row['Waehrung']
                if len(waehrung) != 3:
                    continue
                
                mainReport.setDevise(waehrung)
                if waehrung == 'EUR':
                    transactions.at[index,'EURrate'] = 1.0
                    transactions.at[index,'Kurs Basis'] = 'K'
                else:
                    dt = row['Datum']
                    if len(str(dt)) >= 10:
                        if mainReport.gvdata.empty:
                            rate = mainReport.getEURRate(waehrung,dt)
                            kbase = 'EZB'
                            if rate == None:
                                if row['Datum'].year != mainReport.year:
                                    continue
                                raise ValueError('syserr: unbekannter Kurs %s'%waehrung)
                        else:    
                            rate = None
                            kbase = None
                            gv = mainReport.gvdata[mainReport.gvdata['Datum'] == dt]
                            vallist = list(gv.columns)
                            if gv.index.size == 1 and 'Erloes in EUR' in vallist and 'FX-Waehrung' in vallist \
                               and str(gv.iloc[0]['Erloes in EUR']) != "nan" and str(gv.iloc[0]['FX-Waehrung']) == waehrung:
                                menge = abs(float(gv.iloc[0]['Menge']))
                                basis = abs(float(gv.iloc[0]['Erloes in EUR']))
                                rate = basis/menge
                                kbase = 'IB'
                            else: 
                                rate = mainReport.getEURRate(waehrung,dt)
                                kbase = 'EZB'
                                if rate == None:
                                    if row['Datum'].year != mainReport.year:
                                        continue
                                    raise ValueError('syserr: unbekannter Kurs %s'%waehrung)
                        transactions.at[index,'EURrate'] = float(rate)
                        transactions.at[index,'Kurs Basis'] = kbase
                    else:
                        transactions.at[index,'EURrate'] = np.nan
                        
        return transactions   
        

    def setCustomerInfo(info,tid):
        if getattr(mainReport, 'vorjahreslauf', False):
            return
        if info in mainReport.cusInfo:
            mainReport.cusInfo[info].append(tid)
        else:
            mainReport.cusInfo[info] = [tid]
                    
    def getHTMLAbr():
        dfs = mainReport.data.st.style.hide()\
                .apply(mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
        htmls = dfs.to_html().replace('<table ','<table class="table" ')                      
        headline = '<h4><strong>Kennungen Aktionen und Optionen</strong></h4>'
        return (htmls,headline)

    def getHTMLAbr2():
        dfs = mainReport.data.st2.style.hide()\
                .apply(mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
        htmls = dfs.to_html().replace('<table ','<table class="table" ')                      
        headline = '<h4><strong>Kennungen Devisen</strong></h4>'
        return (htmls,headline)

    def getHTMLIBAbr():
        abr_codes = mainReport.data.abr['Code'].tolist()
        abr_index = mainReport.data.abr['Code'].index.tolist()
        for c in mainReport.codes:
            if c in abr_codes:
                i = abr_codes.index(c.strip())
                abr_codes.pop(i)  
                abr_index.pop(i) 
        dfs = mainReport.data.abr.style.hide()\
                .apply(mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                .hide(subset=abr_index, axis=0)\
                .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
        htmls = dfs.to_html().replace('<table ','<table class="table" ')                      
        headline = '<h4><strong>IB Codes</strong></h4>'
        return (htmls,headline)

    def createDetailedReport(self):
        
        if self.devisenRelevant:
            rep = {'Typ':[],'Tid':[],'Beschreibung':[],'W&auml;hrung':[],'Datum':[],'Betrag':[],'Betrag(EUR)':[],'Devisen Ertrag (EUR)':[],'Gesamt Ertrag (EUR)':[]}
        else:
            rep = {'Typ':[],'Tid':[],'Beschreibung':[],'W&auml;hrung':[],'Datum':[],'Betrag':[],'Betrag(EUR)':[]}
        ertrag = None   
        if self.name not in mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year]:
            
            self.pdReport = pd.DataFrame()
            return
        td = mainReport.data.ibb[mainReport.aktivesKonto][mainReport.year][self.name]
        td = mainReport.convertEUR(td)
        for index, row in td.iterrows():
            if row['info_type'] == 'Data':
                sdat = str(row['Datum'])
                if sdat != 'NaT' and sdat != "nan": 
                    y = int(row['Datum'].strftime("%Y"))
                    if y != mainReport.year:
                        continue
                else:
                    continue
                
                betrag = float(row['Betrag'])
                if betrag == 0.0:
                    continue
                if ertrag == None:
                    ertrag = 0
                rep['Typ'].append(self.name)
                rep['Tid'].append(row['Tid'])
                rep['Beschreibung'].append(row['Beschreibung'])
                waehrung = row['Waehrung']
                rep['W&auml;hrung'].append(waehrung)
                dt = row['Datum'].strftime("%d.%m.%Y")
                rep['Datum'].append(dt)
                rep['Betrag'].append(betrag)
                betrag_EUR = round(betrag * row['EURrate'],2)
                ertrag += betrag_EUR
                if self.devisenRelevant:
                    rep['Devisen Ertrag (EUR)'].append(0.0)
                    rep['Gesamt Ertrag (EUR)'].append(betrag_EUR)                    
                reason = 'ED' if betrag > 0 else 'AD'
                mainReport.devisenKonten[waehrung].movement(row['Datum'],betrag,row['EURrate'],False,self,row['Tid'],reason,row['Kurs Basis'],reason)
                rep['Betrag(EUR)'].append(betrag_EUR)  
        self.pdReport = pd.DataFrame(rep)
        self.ertrag = ertrag
        
        

    def getSummary(self,df,sum_column,columns,hide=None):
        if hide!=None:
            df = df.copy()
            df = df.drop(hide)
        summary = df[columns].replace('', 0.0).agg(["sum"], axis=0)           
        data_top = df.head() 
        sumd = {}
        for dh in data_top:
            if dh == sum_column:
                sumd[dh] = '<strong>Summe</strong>'
                continue
            sumd[dh] = '' if dh not in summary.head() else '<strong>'+ \
            format("%.2f"%round(summary[dh].values[0],2)).replace('.',',')+'</strong>'
        return pd.DataFrame([sumd]).style.set_properties(**{'text-align': 'right'}, subset=columns)

    def getHTML(self, hide=None):
        if self.ertrag != None:
            if hide != None:
                if hide == 'negative':
                    self.pdR = self.pdReport[self.pdReport['Gesamt Ertrag (EUR)'] >= 0]
                elif hide == 'positive':
                    self.pdR = self.pdReport[self.pdReport['Gesamt Ertrag (EUR)'] <= 0]
            else:
                self.pdR = self.pdReport
            if self.devisenRelevant:
                summary_style = self.getSummary(self.pdR,'Beschreibung',['Betrag(EUR)','Devisen Ertrag (EUR)','Gesamt Ertrag (EUR)'])
                rightset = ['Betrag','Betrag(EUR)','Devisen Ertrag (EUR)','Gesamt Ertrag (EUR)']
            else:
                summary_style = self.getSummary(self.pdR,'Beschreibung',['Betrag(EUR)'])
                rightset = ['Betrag','Betrag(EUR)']
            dfs = self.pdR.style.hide()\
                    .concat(summary_style)\
                    .format(precision=self.precision, decimal=",")\
                    .set_properties(**{'text-align': 'right'}, subset=rightset)\
                    .hide(subset=['Typ'], axis=1)\
                    .apply(mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
            htmls = dfs.to_html().replace('<table ','<table class="table" ')
        else:
            htmls = None
        headline = '<h4><strong>'+self.getSummaryText()+'</strong></h4>'
        return (htmls,headline)

    def getSummaryText(self):
        return self.name

    def getStatistic(self):
        return

    def formRendite(self,s,props):
        return np.where(self.renditecoloring, props, '')

    def renditeDetails(self, rtype=None):
        
        
        lastsymbol = None
        menge = None
        dataList = {'Name':[], 'Rendite %' : [], 'Ertrag (EUR)' : [], 'Einzelertrag (EUR)' : [], 'Symbol' : [], 'gehaltene Tage' : []}
        year = None        
        for name,row in self.pdReport.iterrows(): 
            symbol = row['Symbol']
            if symbol != lastsymbol:
                balance = 0
                lastsymbol = symbol
                tradeopendate = None
            code = row['IB Code']
            ea = row['E/A (EUR)']
            ertrag = row['Gesamt Ertrag (EUR)']
            menge = row['Menge']
            if code.find('C')>=0:                
                try:
                    tradeclosedate = datetime.strptime(row['Datum'], '%d.%m.%Y')
                except:
                    continue                
                if tradeopendate != None and tradeopendate <= tradeclosedate:
                    balance += ertrag
                    dayshold = int((tradeclosedate - tradeopendate)/timedelta(days=1) + 1)
                    ertragClose = ertrag
                    gesamtErtrag = ertragOpen + ertragClose
                    if eaopen != 0:
                        rendite = gesamtErtrag/abs(eaopen)*100.0
                    else:
                        rendite = np.nan
                    
                    dataList['Name'].append(symbol)
                    dataList['Symbol'].append(symbol)
                    dataList['Rendite %'].append(rendite)
                    dataList['Ertrag (EUR)'].append(gesamtErtrag)
                    dataList['Einzelertrag (EUR)'].append(gesamtErtrag/abs(menge))
                    dataList['gehaltene Tage'].append(dayshold)
            if code.find('O')>=0:
                dateo = row['Datum']
                if year == None:
                    year = int(row['Datum'][-4:])
                try:
                    tradeopendate = datetime.strptime(dateo, '%d.%m.%Y')
                except:
                    tradeopendate = None
                    continue
                ertragOpen = ertrag
                eaopen = ea
                
                
        if len(dataList['Name']) == 0:
            return None
        self.renditeList = pd.DataFrame(dataList)
        symbols = sorted(set(self.renditeList['Name']))
        

        
        dataList = {'Name' : [], 'Symbol' : [], 'Rendite %' : [], 'gehaltene Tage' : [] }
        y = year
        for s in symbols:            
            sdata = self.renditeList[self.renditeList['Name'] == s]
            rendite = sdata['Rendite %'].mean()
            einzelertrag = sdata['Einzelertrag (EUR)'].mean()
            dayshold = sdata['gehaltene Tage'].mean()
            ertrag = sdata['Ertrag (EUR)'].mean()
            mainReport.data.statistic.setSymValue(self.name,s,'Ertrag (EUR)',ertrag,y)
            mainReport.data.statistic.setSymValue(self.name,s,'Einzelertrag (EUR)',einzelertrag,y)
            mainReport.data.statistic.setSymValue(self.name,s,'Rendite %',rendite,y)
            mainReport.data.statistic.setSymValue(self.name,s,'Anzahl',sdata.index.size,y)    
            mainReport.data.statistic.setSymValue(self.name,s,'gehaltene Tage',dayshold,y)
            dataList['Name'].append(s)
            dataList['Symbol'].append(s)
            dataList['Rendite %'].append(rendite)
            dataList['gehaltene Tage'].append(dayshold)
        self.renditeList = pd.DataFrame(dataList).sort_values(by=['Rendite %'],ascending=False)
        symbols = list(self.renditeList['Symbol'])
        

        
        valueNames = ['Rendite %','gehaltene Tage']        
        if mainReport.data.statistic.community:
            gdata = mainReport.data.statistic.getGlobalL1Data(self.name)
            if gdata.empty:
                gdata = pd.DataFrame(columns=valueNames+['transaction'])
            
        
        dataList = {}
        dataList['Name'] = ['Mittelwert']
        dataList['Symbol'] = ['Gesamt']
        if mainReport.data.statistic.community:
            dataList['Name'].append('Community Mittelwert')
            dataList['Symbol'].append('Gesamt')
        for h in valueNames:
            dataList[h] = [self.renditeList[h].mean()]
            if mainReport.data.statistic.community:
                dataList[h].append(gdata[h].mean())
        gm = pd.DataFrame(dataList)
        
        
        if mainReport.data.statistic.community:
            newList = pd.DataFrame()
            for s in symbols:
                dataList = {}
                sdata = self.renditeList[self.renditeList['Name'] == s]
                gsdata = gdata[gdata['transaction'] == s]
                gsdatasize = gsdata.index.size
                if gsdatasize >= 5:
                    dataList['Name'] = [s + ' Community']    
                    dataList['Symbol'] = [s]
                    for h in valueNames:
                        dataList[h] = [gsdata[h].mean()]
                    lm = pd.DataFrame(dataList)
                    newList = pd.concat([newList,sdata,lm],ignore_index=True)
                else:
                    newList = pd.concat([newList,sdata],ignore_index=True)
            self.renditeList = pd.concat([newList,gm],ignore_index=True)
        
        
        self.renditecoloring = []
        col = False 
        lastsymbol = None
        for i,r in self.renditeList.iterrows():
            if r['Symbol'] != lastsymbol:
                lastsymbol = r['Symbol']
                col = not col
            self.renditecoloring.append(col)
        dfs = self.renditeList.style.format(precision=2, decimal="," , subset=['Rendite %'], na_rep='')\
                .format(precision=0, decimal="" , subset=['gehaltene Tage'], na_rep='')\
                .hide()\
                .hide(subset=['Symbol'], axis=1)\
                .set_properties(**{'text-align': 'right'}, subset=valueNames)\
                .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])\
                .apply(self.formRendite, props='background-color:ghostwhite', axis=0)
        htmls = dfs.to_html().replace('<table ','<table class="table" ')
        htmllist = []
        htmllist.append([None,self.transactiontype +' Rendite-Details',htmls,''])  
        txt = '''
        <b>Rendite %</b> = ErtragEUR / InvestEUR<br>
        '''
        htmllist.append([None,'',txt,''])
        return htmllist

    def getTransactions(self):
        if not self.transactions.empty:
            return self.transactions
        if self.ertrag == None or self.pdReport.empty or not self.ertragsRelevant:
            return self.transactions
        if 'Betrag(EUR)' in self.pdReport.columns:
            ret = self.pdReport[['Datum','Betrag(EUR)']]
            self.transactions = ret.rename(columns={'Betrag(EUR)':'Gesamt Ertrag (EUR)'})
            return self.transactions
        if 'Gesamt Ertrag (EUR)' not in self.pdReport.columns:
            raise ValueError('syserr: todo ' + self.name)
        if 'E/A (EUR)' in self.pdReport.columns:
            self.transactions = self.pdReport[['Datum','E/A (EUR)','Gesamt Ertrag (EUR)']]
        else:
            self.transactions = self.pdReport[['Datum','Gesamt Ertrag (EUR)']]
        return self.transactions

    def getTransactionsDetailed(self):
        
        if not self.transactionsdetailed.empty:
            return self.transactionsdetailed
        if self.name != "Devisen":
            if self.ertrag == None or self.pdReport.empty:
                return self.transactionsdetailed
            if not self.ertragsRelevant and self.name == "Verleihzinsen":
                return self.transactionsdetailed
            if not 'Tid' in self.pdReport.columns:
                raise ValueError('syserr: todo no Tid')
        data = []
        lastsymbol = None
        symbol = ""
        typname = ""
        if self.name == "Devisen":   
            waehrungen = list(mainReport.waehrungen.keys())
            report = pd.DataFrame()
            for w in waehrungen:
                wdev = mainReport.waehrungen[w]
                
                if wdev.waehrung == None or wdev.waehrung == "EUR" or wdev.pdReport.empty:
                    continue
                
                rep = wdev.pdReport[wdev.pdReport["Anlass"] == "KS"].copy()
                if not rep.empty:
                    rep["Symbol"] = w
                    rep["W&auml;hrung"] = w
                    report = pd.concat([report,rep],ignore_index=True)
                
                rep = wdev.pdReport.drop(index=wdev.hidelistNotDirectErtrag)
                if not rep.empty:
                    rep["Symbol"] = w
                    rep["W&auml;hrung"] = w
                    report = pd.concat([report,rep],ignore_index=True)
            if report.empty:
                return self.transactionsdetailed
            report["Datum"] = pd.to_datetime(report["Datum"])
            report["Datum"] = report['Datum'].dt.strftime("%d.%m.%Y")
            typname = "Devisen-Ertrag"
        else:
            report = self.pdReport
            typname = self.name

        for index,row in report.iterrows():
            
            items = {}
            if int(row["Datum"][-4:]) != mainReport.year:
                continue
            items["Datum"] = row["Datum"]
            items["Zeit"] = row["Zeit"] if "Zeit" in row else ""              
            items["Tid"] = row["Tid"]
            items["Flag"] = 0
            still = False
            if "Kenn." in row:
                k = row["Kenn."]
                if k == "GSLo" or k == "AVLo" or k == "AKLo" or k == "WVLo":
                    items["Flag"] = 1 
                still = k == "GS" or k == "S" or k == "SSP"                
            items["Typ"] = typname
            items["Ertragsart"] = ""
            items["Symbol"] = ""      
            items["Verwendung"] = ""
            art = ""
            option = False
            if self.name == "Aktien- und Indexoptionen" or self.name == "Optionen auf Futures":
                option = True                    
            if "Art" in row:
                art = row['Art']
                if art in ["Aktie","ETF"]:
                    art = "#" + art
                else:
                    art = "#-"
            if "Symbol" in row:
                if lastsymbol != row["Symbol"]:
                    lastsymbol = row["Symbol"]
                    match = re.match(r"^[A-Za-z]+", row["Symbol"])
                    symbol = match.group(0) if match else ""                    
                items["Symbol"] = symbol
            if "Bezeichnung" in row:
                items["Verwendung"] = html.unescape(row["Bezeichnung"])            
                if self.name == "Devisen":
                    eaname = "E/A " + symbol
                    if eaname in row:
                        items["Verwendung"] += " (" + symbol + " " + f"{row[eaname]:.2f}" + ")"
            elif "Beschreibung" in row:
                items["Verwendung"] = row["Beschreibung"]
                match = re.match(r"^[A-Za-z]+", row["Beschreibung"])
                sym = match.group(0) if match else ""
                items["Symbol"] = sym
            elif "Symbol" in row:
                items["Verwendung"] = row["Symbol"]            
                if "IB Code" in row:
                    items["Verwendung"] += ", Code:" + row["IB Code"]
            if "Menge" in row:
                items["Menge"] = row["Menge"]
            else:
                items["Menge"] = 1 
            items["Währung"] = None
            items["E/A"] = None
            items["EUR Rate"] = None
            items["subsymbol"] = None
            if "W&auml;hrung" in row:
                items["Währung"] = row["W&auml;hrung"]  
                if items["Währung"] == "EUR":
                    items["EUR Rate"] = 1.0
            else:
                print(row.to_dict())
                raise ValueError('syserr: todo no Währung')
            if "E/A" in row and pd.notna(row["E/A"]):
                items["E/A"] = round(row["E/A"],2) 
            elif "E/A (EUR)" in row and pd.notna(row["E/A (EUR)"]) and items["Währung"] == "EUR":
                items["E/A"] = round(row["E/A (EUR)"],2)
            if "EURrate" in row:
                if pd.notna(row["EURrate"]):
                    items["EUR Rate"] = row["EURrate"]
            elif items["Währung"] != None and items["Währung"] != "EUR" \
                    and "E/A" in row and pd.notna(row["E/A"]) \
                    and "E/A (EUR)" in row and pd.notna(row["E/A (EUR)"]) \
                    and row["E/A"] != 0:
                items["EUR Rate"] = row["E/A (EUR)"] / row["E/A"]
            items["E/A (EUR)"] = None
            items["Devisen Ertrag (EUR)"] = None
            items["Ertrag (EUR)"] = None
            if option:
                items["subsymbol"] = row["Symbol"]
                if still and int(self.pdReport.iloc[int(row['Stillhalter Startindex'])]["Datum"][-4:]) == mainReport.year:
                    art = "#Stillhalter"
                else:
                    art = "#Option"
            if "E/A (EUR)" in row and pd.notna(row["E/A (EUR)"]):
                items["E/A (EUR)"] = round(row["E/A (EUR)"],2)
            elif "Betrag(EUR)" in row and pd.notna(row["Betrag(EUR)"]):
                items["Ertrag (EUR)"] = round(row["Betrag(EUR)"],2)
            elif "E/A EUR" in row and pd.notna(row["E/A EUR"]):
                items["E/A (EUR)"] = round(row["E/A EUR"],2)
            else:
                print(row.to_dict())
                raise ValueError('syserr: todo no E/A')
            if "Devisen Ertrag (EUR)" in row and pd.notna(row["Devisen Ertrag (EUR)"]) \
                    and row["Devisen Ertrag (EUR)"] != 0 and self.name != "Quellensteuer":
                items["Devisen Ertrag (EUR)"] = row["Devisen Ertrag (EUR)"]
            else:
                items["Devisen Ertrag (EUR)"] = 0.0
            if "Gesamt Ertrag (EUR)" in row and pd.notna(row["Gesamt Ertrag (EUR)"]):
                items["Ertrag (EUR)"] = round(row["Gesamt Ertrag (EUR)"],2)
            elif "Ertrag EUR" in row and pd.notna(row["Ertrag EUR"]):
                items["Ertrag (EUR)"] = round(row["Ertrag EUR"],2)
            elif items["Ertrag (EUR)"] is None or pd.isna(items["Ertrag (EUR)"]):
                print(row.to_dict())
                raise ValueError('syserr: todo no Ertrag (EUR)')
            items["Ertragsart"] = art
            if items["E/A (EUR)"] is None or pd.isna(items["E/A (EUR)"]):
                items["E/A (EUR)"] = items["Ertrag (EUR)"]
            if items["EUR Rate"] is None or pd.isna(items["EUR Rate"]):
                t = datetime.strptime(row["Datum"], '%d.%m.%Y').date()
                items["EUR Rate"] = mainReport.getEURRate(items["Währung"],t)
            if items["EUR Rate"] is None or pd.isna(items["EUR Rate"]):
                raise ValueError('syserr: todo no EUR Rate')
            if items["E/A"] is None or pd.isna(items["E/A"]):
                if items["EUR Rate"] == 0:  
                    items["Flag"] = 1
                else:
                    items["E/A"] = round(items["E/A (EUR)"] / items["EUR Rate"],2)
            
            
            items["Devisen Ertrag innerhalb Jahresfrist (EUR)"] = 0.0
            if self.name == "Devisen":
                spalte = "Ertrag innerhalb Jahresfrist EUR"
                if spalte in row and pd.notna(row[spalte]) and row["Anlass"] in ("VD", "VE", "AT", VORTRAGSKORREKTUR):
                    items["Devisen Ertrag innerhalb Jahresfrist (EUR)"] = row[spalte]
            elif items["Devisen Ertrag (EUR)"] != 0.0:
                items["Devisen Ertrag innerhalb Jahresfrist (EUR)"] = \
                    getattr(self, 'devisenInnerhalb', {}).get(row["Tid"], 0.0)
            data.append({**items})
        self.transactionsdetailed = pd.DataFrame(data)
        return self.transactionsdetailed

    def consistCheck(self):
        if self.pdReport.empty:
            return
        col = list(self.pdReport.columns)
        if not "E/A" in col or not "Ertrag" in col or not "Symbol" in col or not "Menge" in col:
            return
        symbols = set(self.pdReport["Symbol"])
        for s in symbols:     
            
            subset = self.pdReport[self.pdReport["Symbol"] == s]
            depot_quantity = self.depot.getUmfang(s)
            depot_lots = self.depot.getAnzahl(s)
            reported_quantity = subset["Menge"].sum()
            if abs(depot_quantity) > 1e-9 or abs(reported_quantity) > 1e-9:
                continue
            if depot_lots != 0:
                diagnostic = self.depot.getLotDiagnostics(s)
                self.lastFifoDiagnostic = diagnostic
                err = ValueError(
                    f'syserr: {self.name} consist check FIFO at {s}, '
                    f'Saldo=0, Restlots={depot_lots}, '
                    f'LotSaldo={diagnostic["lot_sum"]:.12g}')
                err.add_note(f'FIFO diagnostic: {diagnostic!r}')
                raise err
            delta = abs(subset["E/A"].sum() - subset["Ertrag"].sum())
            err = None
            if delta > 1.0:
                err = f"syserr: {self.name} consist check (1) Ertrag at {s}, E/A Sum={subset['E/A'].sum():.2f}, Ertrag Sum={subset['Ertrag'].sum():.2f}, delta={delta:.2f}"

            if "E/A (EUR)" in col and "Ertrag (EUR)" in col and err == None:
                delta = abs(subset["E/A (EUR)"].sum() - subset["Ertrag (EUR)"].sum())
                if delta > 1.0:
                    err = f"syserr: {self.name} consist check (2) Ertrag EUR at {s}, delta {delta:.2f}"
                    
            if err != None:
                print(err)
                rows = []
                eas = 0
                es = 0
                
                for index, row in subset.iterrows():
                    ea_eur = row.get("E/A (EUR)", 0.0)
                    ertrag_eur = row.get("Ertrag (EUR)", 0.0)
                    ea_eur = 0.0 if pd.isna(ea_eur) else ea_eur
                    ertrag_eur = 0.0 if pd.isna(ertrag_eur) else ertrag_eur
                    eas += ea_eur
                    es += ertrag_eur
                    att = "!" if eas != es else ""
                    
                    rows.append({
                        "Tid": row.get("Tid", ""),
                        "Symbol": row.get("Symbol", s),
                        "Menge": row.get("Menge", ""),
                        "E/A": row.get("E/A", ""),
                        "Ertrag": row.get("Ertrag", ""),
                        "Prov.": row.get("Prov.", ""),
                        "E/A (EUR)": row.get("E/A (EUR)", ""),
                        "Ertrag (EUR)": row.get("Ertrag (EUR)", ""),
                        "E/A kum": eas,
                        "Ertrag kum": es,
                        "att": att
                    })
                
                
                df_out = pd.DataFrame(rows)
                print(df_out.to_string())
                print("Vergleiche den Kummulationsverlauf, der letzten Spalten der Tabelle")
                raise ValueError(err)
