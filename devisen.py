import pandas as pd
import numpy as np
import copy as  cp
from datetime import date, datetime, timedelta, time
from mainreport import VORTRAGSKORREKTUR, mainReport, devisenKonto

dbgTid = '___None___'
DIREKTE_ANLAESSE = ('VD', 'VE', 'AT', VORTRAGSKORREKTUR)



def _tradeRate(betrag_EUR, betrag_Devisen, tid):
    if pd.isna(betrag_EUR) or pd.isna(betrag_Devisen):
        raise ValueError(
            f'cuserr: Devisentransaktion {tid} enthält keinen gültigen Betrag.')
    if betrag_EUR == 0:
        return None
    if betrag_Devisen == 0:
        raise ValueError(
            f'cuserr: Devisentransaktion {tid} hat bei einem EUR-Betrag '
            'ungleich 0 eine Menge von 0.')
    return abs(betrag_EUR / betrag_Devisen)

class devisenReport(mainReport):
    defrep = {'Typ':[],'Tid':[],'Datum':[],'Kennung':[],'Bezeichnung':[],'Anlass':[],'E/A ___':[],'EURrate':[],'Kurs Basis':[],'Prov. EUR':[],'E/A EUR':[],'Ertrag EUR':[],'used':[]}

    def __init__(self):
        super().__init__()
        self.pdReport = pd.DataFrame()
        self.ertragsRelevant = False
        self.waehrung = None
        self.htmsize = -1
        self.devisendirektertrag = 0
        self.devisenabschluss = 0
        self.hidelistNotDirectErtrag = []
        self._resetFrist()

    
    SPALTE_INNERHALB = 'Ertrag innerhalb Jahresfrist EUR'

    def _resetFrist(self):
        
        self.ertragInnerhalb = 0.0
        self.ertragAusserhalb = 0.0
        self.ertragUnbekannt = 0.0
        
        self.ertragInId100 = 0.0
        self.ertragInId100Innerhalb = 0.0
        
        
        self.ertragInnerhalbOhneId180 = 0.0

    def _addFrist(self, row, win):
        
        if 'win_innerhalb' in row:
            self.ertragInnerhalb += row['win_innerhalb']
            self.ertragAusserhalb += row['win_ausserhalb']
            self.ertragUnbekannt += row['win_unbekannt']
        else:
            self.ertragInnerhalb += win

    def _addId100(self, row, win):
        self.ertragInId100 += win
        self.ertragInId100Innerhalb += row['win_innerhalb'] if 'win_innerhalb' in row else win

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.ertrag},{self.waehrung})"

    def getSummaryText(self):
        if self.waehrung == None:
            return 'Devisen Gesamt-Ertrag'
        else:
            return 'Devisen Ertrag ' + self.waehrung

    def createReport(self,name):
        
        
        self.name = name
        self.waehrung = None
        self.ertrag = None  
        self.ertrag = 0
        self._resetFrist()
        mainReport.reflist = []
        prelist = list(mainReport.devisenKonten)
        for w in prelist:               
            dreport = devisenReport()
            mainReport.waehrungen[w] = dreport
            dreport.createDetailedReportP1(name,w)
        finallist = list(mainReport.devisenKonten)
        newitems = []
        for w in finallist:
            if w not in prelist:
                newitems.append(w)    
        for w in newitems:               
            dreport = devisenReport()
            mainReport.waehrungen[w] = dreport
            dreport.createDetailedReportP1(name,w)
        for w in finallist:  
            dreport = devisenReport.waehrungen[w]
            dreport.createDetailedReportP2(name,w)
            if dreport.ertrag != None:
                self.ertrag += dreport.ertrag
                self.devisendirektertrag += dreport.devisendirektertrag
                self.devisenabschluss += dreport.devisenabschluss
                self.ertragInnerhalb += dreport.ertragInnerhalb
                self.ertragAusserhalb += dreport.ertragAusserhalb
                self.ertragUnbekannt += dreport.ertragUnbekannt
                self.ertragInId100 += dreport.ertragInId100
                self.ertragInId100Innerhalb += dreport.ertragInId100Innerhalb
                self.ertragInnerhalbOhneId180 += dreport.ertragInnerhalbOhneId180
        
        for ref in mainReport.reflist:
            
            ref.recalcSum()

    def createDetailedReportP1(self,name,waehrung):
        if waehrung == 'EUR' or not mainReport.devisenKonten[waehrung].currency.supported:
            return
        self.name = name
        self.waehrung = waehrung
        self.ertrag = None
        rep = cp.deepcopy(devisenReport.defrep)
        
        for index, row in mainReport.transactions.iterrows():            
            if row['info_type'] == 'Data' and row['Vermoegenswertkategorie'] == 'Devisen':
                if str(row['Datum']) != 'NaT':   
                    y = int(row['Datum'].strftime("%Y"))
                    if y != mainReport.year:
                        continue
                else:
                    continue
                waehrung = row['Waehrung']
                if waehrung != self.waehrung:
                    continue
                    
                
                if 'Provisionseink. EUR' in row:
                    prov = float(row['Provisionseink. EUR'])
                    if pd.isna(prov):
                        prov = 0.0
                else:
                    
                    prov = 0
                    items = row.keys()
                    for i in items:
                        if i.find('Provisionseink.') == 0:
                            prov = float(row[i])
                            ilist = i.split()    
                            if len(ilist) == 2:
                                w1 = ilist[1]
                                mainReport.setDevise(w1)
                                rate = mainReport.devisenKonten[w1].currency.getEURRate(row['Datum'])
                                prov_EUR = prov * rate
                                ref = None
                                if w1 == waehrung:
                                    ref = self
                                mainReport.devisenKonten[w1].DeviseninEUR(row['Datum'],prov,rate,ref,row['Tid'],'VD','EZB')
                                
                                prov = prov_EUR
                rep['Prov. EUR'].append(prov)
                rep['Typ'].append('Devisen')
                rep['Tid'].append(row['Tid'])
                rep['Datum'].append(row['Datum'])
                rep['Kurs Basis'].append(row['Kurs Basis'])
                kennung = ''
                bezeichnung = ''
                kurs = 1
                win = 0.0
                art = ''
                if row['Symbol'].find('EUR') >= 0:
                    if row['Waehrung'] == 'EUR':
                        betrag_EUR = round(float(row['Erloes'])-prov,2)
                        betrag_Devisen = round(float(row['Menge']),2)
                    else:
                        betrag_EUR = round(float(row['Menge'])+prov,2)
                        betrag_Devisen = round(float(row['Erloes']),2)
                else:
                    
                    
                    
                    w1 = row['Symbol'][:3]
                    w2 = row['Waehrung']
                    idn = mainReport.getFreeID(row['Datum'])
                    
                    betrag_w2 = round(float(row['Erloes'])-prov,2)
                    betrag_w1 = round(float(row['Menge']),2)
                    mainReport.setDevise(w1)
                    mainReport.setDevise(w2)
                    
                    rate = mainReport.devisenKonten[w1].currency.getEURRate(row['Datum'])
                    betrag_EUR = betrag_w1 * rate
                    ref = None
                    if w1 == waehrung:
                        ref = self
                    mainReport.devisenKonten[w1].DeviseninEUR(row['Datum'],betrag_w1,rate,ref,row['Tid'],'VD','EZB')
                    
                    pos = len(rep['Typ'])-1
                    rep['Typ'].insert(pos,'Devisen')
                    rep['Prov. EUR'].insert(pos,prov)
                    rep['Tid'].insert(pos,idn)
                    rep['Datum'].insert(pos,row['Datum'])
                    rep['Kurs Basis'].insert(pos,'EZB')
                    rep['Bezeichnung'].insert(pos,w1+'.EUR.'+w2)
                    rep['Kennung'].insert(pos,'DEV')
                    rep['Ertrag EUR'].insert(pos,win)
                    rep['Anlass'].insert(pos,'KD')
                    rep['E/A ___'].insert(pos,betrag_w1)
                    rep['E/A EUR'].insert(pos,betrag_EUR)
                    rep['EURrate'].insert(pos,rate)
                    rep['used'].insert(pos,None)
                    
                    betrag_Devisen = betrag_w2
                    bezeichnung = 'EUR.'+w2
                trade_rate = _tradeRate(betrag_EUR, betrag_Devisen, row['Tid'])
                if trade_rate is not None:
                    kurs = trade_rate
                    if betrag_EUR < 0:
                        mainReport.devisenKonten[waehrung].EURinDevisen(row['Datum'],betrag_EUR,kurs,self,row['Tid'],'KD',row['Kurs Basis']) 
                        kennung = 'DEA'
                        art = 'KD'
                        bezeichnung = 'Devisen Anschaffung'
                        betrag_EUR *= -1
                    else:
                        mainReport.devisenKonten[waehrung].DeviseninEUR(row['Datum'],betrag_Devisen,kurs,self,row['Tid'],'VD',row['Kurs Basis'])
                        kennung = 'DEV'
                        art = 'VD'
                        bezeichnung = 'Devisen Verkauf'
                        betrag_EUR *= -1
                rep['Bezeichnung'].append(bezeichnung)
                rep['Kennung'].append(kennung)
                rep['Ertrag EUR'].append(win)
                rep['Anlass'].append(art)
                rep['E/A ___'].append(betrag_Devisen)
                rep['E/A EUR'].append(betrag_EUR)  
                rep['EURrate'].append(kurs)
                rep['used'].append(None)
                
        self.pdReport = pd.DataFrame(rep)
        self.pdReport = self.pdReport.rename(columns={"E/A ___":"E/A "+self.waehrung})
        
        
        

    def createDetailedReportP2(self,name,waehrung):
        
        if waehrung == 'EUR' or not mainReport.devisenKonten[waehrung].currency.supported:
            return
        if waehrung != self.waehrung:
            raise ValueError('syserr: todo')
        self.ertrag = 0
        self._resetFrist()
        
        
        rep = cp.deepcopy(devisenReport.defrep)
        rep[devisenReport.SPALTE_INNERHALB] = []
        self.pdReport[devisenReport.SPALTE_INNERHALB] = 0.0
        mainReport.devisenKonten[self.waehrung].setdataframe()
        base = mainReport.devisenKonten[self.waehrung].dfbase
        for index,row in base.iterrows():
            if int(row['Datum'].strftime("%Y")) != mainReport.year:
                raise ValueError(
                    'syserr: unerwartetes Jahr im Devisenkonto ' +
                    row['Datum'].strftime("%Y"))
            
            win = 0.0
            if row['Tid'] == dbgTid:
                print(row.to_dict())
            ref = row['ref']
            cash_buchung = row['Anlass'] in ('ET', 'AT', VORTRAGSKORREKTUR)
            if cash_buchung:
                win = row['win']
                self.ertrag += win
                self._addFrist(row, win)
                if row['Anlass'] in ('AT', VORTRAGSKORREKTUR):
                    self._addId100(row, win)
            elif ref is None and self.waehrung in row:  
                ref = self
                win = row['win']
                
                if row['Anlass'] in ('VD', 'VE'):
                    self._addId100(row, win)
                    self.ertragInnerhalbOhneId180 += row['win_innerhalb']
            elif ref == self:
                win = row['win']
                i = self.pdReport.index[(self.pdReport['Datum'] == row['Datum']) & (self.pdReport['E/A '+self.waehrung] == row[self.waehrung])].tolist()
                if len(i) == 1:
                    i = i[0]
                    self.pdReport.at[i,'Ertrag EUR'] = win
                    self.pdReport.at[i,'used'] = row['used']
                    self.pdReport.at[i,devisenReport.SPALTE_INNERHALB] = row['win_innerhalb']
                    self.ertrag += win
                    self._addFrist(row, win)
                    if row['Anlass'] in ('VD', 'VE'):
                        self._addId100(row, win)
                continue
            rep['Typ'].append('V')
            rep['Prov. EUR'].append(0.0)
            rep['Datum'].append(row['Datum'])
            rep['Kurs Basis'].append(row['Kurs Basis'])
            
            kennung = ''
            betrag_Devisen = row[self.waehrung]
            kurs = row['EURrate']
            betrag_EUR = betrag_Devisen*kurs
            otid = row['Tid']
            tid = otid
            bezeichnung = ref.name
            if row['Anlass'] == VORTRAGSKORREKTUR:
                kennung = 'DUV'
                bezeichnung = 'Korrektur zum Devisenvortrag'
            elif cash_buchung:
                kennung = 'DEA' if row['Anlass'] == 'ET' else 'DUV'
                bezeichnung = 'Geldtransfer Eingang' if row['Anlass'] == 'ET' else 'Geldtransfer Ausgang'
            elif ref.devisenRelevant:
                if ref.name == 'konto'+self.waehrung:
                    if index == 0:
                        bezeichnung = 'Er&ouml;ffnungs Transaktion'
                    else:
                        bezeichnung = 'Abschluss Transaktion'
                        win = row['win']
                        self.ertrag += win
                        self._addFrist(row, win)
                        
                        if row['Anlass'] in ('VD', 'VE'):
                            self._addId100(row, win)
                    kennung = 'DKV'
                else:
                    if ref not in devisenReport.reflist:
                        devisenReport.reflist.append(ref)
                    if ref.devisenErtrag == 'Erloes' or betrag_Devisen < 0:
                        bezeichnung = ref.getInfo(otid)
                        win = row['win']
                        kennung = 'DUV'
                        self.ertrag += win  
                        self._addFrist(row, win)
                        ai = ref.pdReport.index[ref.pdReport['Tid'] == otid].tolist()
                        if len(ai) == 1:
                            ai = ai[0]
                            if ref.pdReport.at[ai,'Devisen Ertrag (EUR)'] == 0.0:
                                
                                
                                if ref.ertragsRelevant:
                                    self._addId100(row, win)
                                ref.pdReport.at[ai,'Devisen Ertrag (EUR)'] = win
                                ref.pdReport.at[ai,'Gesamt Ertrag (EUR)'] = win + ref.pdReport.loc[ai,'Gesamt Ertrag (EUR)']
                                if not hasattr(ref, 'devisenInnerhalb'):
                                    ref.devisenInnerhalb = {}
                                ref.devisenInnerhalb[otid] = row['win_innerhalb']
                                if 'davon innerhalb Jahresfrist (EUR)' in ref.pdReport.columns:
                                    ref.pdReport.at[ai,'davon innerhalb Jahresfrist (EUR)'] = row['win_innerhalb']
                        else:
                            raise ValueError(
                                'syserr: Devisenvorgang nicht eindeutig')
                            
                    else:
                        bezeichnung = ref.getInfo(otid)
                        kennung = 'DUA'
            else:
                if bezeichnung == 'Quellensteuer':
                    kennung = 'DST'
                else: 
                    kennung = 'DER'
                    bezeichnung = bezeichnung + ' Ertrag'      
            rep['Tid'].append(tid)
            rep['Bezeichnung'].append(bezeichnung)
            rep['Ertrag EUR'].append(win)
            rep['Anlass'].append(row['Anlass'])
            rep['E/A ___'].append(betrag_Devisen)
            rep['E/A EUR'].append(betrag_EUR) 
            rep['EURrate'].append(kurs)
            rep['Kennung'].append(kennung)
            rep['used'].append(row['used'])
            rep[devisenReport.SPALTE_INNERHALB].append(row['win_innerhalb'] if win != 0.0 else 0.0)
            

        df = pd.DataFrame(rep)
        df = df.rename(columns={"E/A ___":"E/A "+self.waehrung})
        self.pdReport = pd.concat([self.pdReport,df],ignore_index=True)
        self.pdReport = self.pdReport.rename(columns={"EURrate":self.waehrung+".EUR"})
        if {'Tid', 'Zeit'}.issubset(mainReport.transactions.columns):
            self.pdReport = self.pdReport.merge(mainReport.transactions[['Tid', 'Zeit']], on='Tid', how='left')
            col = self.pdReport.pop('Zeit').fillna(time(23, 59, 59))
        else:
            col = time(23, 59, 59)
        self.pdReport.insert(3, 'Zeit', col)    
        if self.pdReport.iloc[0]['Anlass'] == "KS":
            self.pdReport.iat[0,3] = time(0, 0, 0)
        self.pdReport = self.pdReport.sort_values(by=['Datum','Zeit','Tid'])
        if mainReport.devisenKonten[self.waehrung].vortrag is not None:
            opening = self.pdReport['Anlass'].isin(('KS', VORTRAGSKORREKTUR))
            self.pdReport.loc[opening, 'Zeit'] = time(0, 0, 0)
            self.pdReport = pd.concat((self.pdReport[opening].sort_values('Tid'), self.pdReport[~opening]))
        '''
        print(self.pdReport)
        print("----details")
        print(mainReport.transactions[(mainReport.transactions["Tid"] == "T2303399") | (mainReport.transactions["Tid"] == "T2303408")].to_string())
        '''

        saldo=[]
        s = 0
        self.hidelistEchteAnschaffung = [] 
        self.hidelistDirectErtrag = [] 
        self.hidelistNotDirectErtrag = [] 

        if len(self.pdReport.index) < 3 and not self.pdReport['Anlass'].isin(('ET', 'AT', VORTRAGSKORREKTUR)).any():
            self.ertrag = None
            self.pdReport = pd.DataFrame()
            return

        ldate = date(1970, 1, 1)
        ltime = time(0, 0, 0)
        for index,row in self.pdReport.iterrows():
            if ldate < row["Datum"]:
                ldate = row["Datum"]
                ltime = row["Zeit"]
            elif row["Datum"] == ldate:
                if ltime <= row["Zeit"]:
                    ltime = row["Zeit"]
                else:
                    raise ValueError('syserr: devisen time error.')  
            else:
                raise ValueError('syserr: devisen time error.')  
            s += row['E/A '+self.waehrung]
            saldo.append(s)
            k = row['Kennung']
            a = row['Anlass']            
            
            if k in ( 'DEA', 'DEV', 'DER', 'DST', 'DKV'):
                self.hidelistEchteAnschaffung.append(index)
            if a not in DIREKTE_ANLAESSE:
                self.hidelistNotDirectErtrag.append(index)
        self.pdReport['Saldo '+self.waehrung] = saldo
        
        
        
        
        dffifo = mainReport.devisenKonten[self.waehrung].dffifobase.sort_values(by=['id','Datum'])[['id','Datum','Tid','Anlass','Saldo '+self.waehrung,self.waehrung+' S','EURrate S','EURS','EURrate E','EURE','Ertrag EUR','Haltetage','Jahresfrist']]
        self.dffifo1 = dffifo.rename(columns={"Datum":"Ereignis-Datum",self.waehrung+" S":"E/A "+self.waehrung,"EURrate S":self.waehrung+".EUR bei Erwerb",\
                                        "EURS":"E/A EUR", "EURrate E":self.waehrung+".EUR zum Ereignis-Datum", "EURE":"EUR zum Ereignis-Datum"})
        self.formAlternate5 = []
        id = None
        idc = 0
        lidx = None
        alternate = True
        self.dffifo1['E/A EUR'] = self.dffifo1['E/A EUR']*-1
        self.dffifo1['EUR zum Ereignis-Datum'] = self.dffifo1['EUR zum Ereignis-Datum']*-1
        for index,row in self.dffifo1.iterrows():
            if id != row['id']:
                if id != None:
                    if idc != 0:
                        idc = 0
                        alternate = not alternate
                id = row['id']
                lidx = index
            else:
                idc += 1
            if alternate:
                self.formAlternate5.append(index)

        
        
        self.dffifo2 = self.pdReport.drop(index=self.hidelistEchteAnschaffung, columns=['Typ','Kennung']).reset_index()
        self.dffifo2['id'] = self.dffifo2.index
        self.dffifo2['Ertrags-Datum'] =  self.dffifo2['Datum']
        self.dffifo2[self.waehrung+'.EUR zum Ertrags-Datum'] =  self.dffifo2[self.waehrung+'.EUR']
        self.dffifo2['E/A EUR zum Ertrags-Datum'] =  self.dffifo2['E/A EUR']
        self.dffifo2['E/A EUR'] = ''
        self.dffifo2 = self.dffifo2.rename(columns={'Datum':'Ereignis-Datum',self.waehrung+'.EUR':self.waehrung+".EUR zum Ereignis-Datum"})
        rep = {'Ereignis-Datum':[],'Tid':[],self.waehrung+'.EUR zum Ereignis-Datum':[],'Bezeichnung':[],'Anlass':[],'E/A '+self.waehrung:[],'E/A EUR':[],'Ertrag EUR':[],\
        'Ertrags-Datum':[],'base':[],self.waehrung+'.EUR zum Ertrags-Datum':[],'E/A EUR zum Ertrags-Datum':[],'id':[],'Saldo Ertrag EUR':[],\
        'Haltetage':[],'Jahresfrist':[]}
        
        fifobase = mainReport.devisenKonten[self.waehrung].dffifobase
        fristInfo = dict(zip(fifobase['Tid'], zip(fifobase['Haltetage'], fifobase['Jahresfrist'])))
        self.hidelist4 = []
        for index,row in self.dffifo2.iterrows():
            
            a = row['Anlass']
            if a in (*DIREKTE_ANLAESSE, 'VA', 'AD'):
                self.hidelistDirectErtrag.append(index) 
            else:
                used = row['used']
                if used == None:
                    continue
                rdeviseneur = row[self.waehrung+'.EUR zum Ertrags-Datum']
                saldo = 0
                for u in used:
                    (id,dat,devisen,eurrate,eur,win,tid) = u
                    
                    anlass = row['Anlass']
                    if anlass == 'VE':
                        continue
                    rep['Ertrags-Datum'].append(row['Ereignis-Datum'])
                    rep['Ereignis-Datum'].append(dat)
                    rep[self.waehrung+'.EUR zum Ereignis-Datum'].append(eurrate)
                    rep[self.waehrung+'.EUR zum Ertrags-Datum'].append(rdeviseneur)
                    rep['E/A EUR zum Ertrags-Datum'].append(rdeviseneur*devisen)
                    rep['E/A '+self.waehrung].append(devisen)
                    if abs(abs(devisen*eurrate) - eur) > 0.001:
                        eur1 = abs(devisen*eurrate)
                        raise ValueError(f"syserr: todo {eur1} {eur}")
                    rep['E/A EUR'].append(devisen*eurrate)
                    ertrag = abs(rdeviseneur*devisen)-eur
                    if abs(ertrag - win) > 0.001: 
                        raise ValueError(
                            'syserr: inkonsistenter Devisenertrag')
                    saldo += ertrag
                    rep['Ertrag EUR'].append(ertrag)
                    rep['Bezeichnung'].append('')
                    rep['Anlass'].append(anlass)
                    rep['id'].append(row['id'])
                    rep['Tid'].append(tid)
                    rep['base'].append(None)
                    rep['Saldo Ertrag EUR'].append(saldo)
                    (htage, frist) = fristInfo.get(tid, (None, ''))
                    rep['Haltetage'].append(htage)
                    rep['Jahresfrist'].append(frist)

        
        df = pd.DataFrame(rep)      
        self.dffifo2 = pd.concat([self.dffifo2,df],ignore_index=True)
        self.dffifo2 = self.dffifo2.sort_values(by=['id','Ertrags-Datum','Bezeichnung'])\
        [['id','Ereignis-Datum','Tid','Bezeichnung','Anlass','E/A '+self.waehrung,self.waehrung+'.EUR zum Ereignis-Datum','E/A EUR','Ertrags-Datum',self.waehrung+'.EUR zum Ertrags-Datum','E/A EUR zum Ertrags-Datum','Ertrag EUR','Saldo Ertrag EUR','Haltetage','Jahresfrist']] 

        self.devisendirektertrag = round(self.pdReport[self.pdReport['Anlass'].isin(DIREKTE_ANLAESSE)]['Ertrag EUR'].sum(),2)
        self.devisenabschluss = round(self.pdReport[(self.pdReport['Anlass'] == 'VE')]['Ertrag EUR'].sum(),2)
        
        
        self.formAlternate4 = []
        self.formBold4 = []
        alternate = False
        id = None
        loc = self.dffifo2.drop(index=self.hidelistDirectErtrag)
        for index,row in loc.iterrows():
            if id != row['id']:
                alternate = not alternate
                id = row['id']
            if alternate:
                self.formAlternate4.append(index)
            if len(row['Bezeichnung'])>0:
                self.formBold4.append(index)
        

    def getHTML(self,id=0):  
        count = 4
        if id == 0:
            size = 0
            res = None
            keys = self.waehrungen.keys()
            for k in keys:
                if self.waehrungen[k].ertrag != None:
                    size += count
                    if res == None:
                        res = self.waehrungen[k]._getHTML(0)
            if size > 0:
                size += 1
                self.htmsize = size 
                res = list(res)
                res.append(size)
                return res
                
        if id == self.htmsize-1:
            return devisenReport._getHTMLAbr()
        else:
            keys = self.waehrungen.keys()
            keyid = 0
            for k in keys:
                if self.waehrungen[k].ertrag != None:
                    if id < keyid + count:
                        res = self.waehrungen[k]._getHTML(id % count)
                        return res
                    else:
                        keyid += count
        return None
        
    def _intern(self, df):
        
        return [c for c in (devisenReport.SPALTE_INNERHALB,) if c in df.columns]

    def _getHTML(self,id):
        if id == 0:
            
            display_report = self.pdReport.copy()
            display_report.loc[display_report['Anlass'] == 'AD' , 'Ertrag EUR'] = 0.0
            dfs = display_report.style.hide()\
                    .format({'Datum': "{:%d.%m.%Y}", self.waehrung+'.EUR': "{:.4f}"}, precision=2, decimal=",")\
                    .set_properties(**{'text-align': 'right'}, subset=[self.waehrung+'.EUR','E/A '+self.waehrung,'E/A EUR','Ertrag EUR','Saldo '+self.waehrung,'Prov. EUR'])\
                    .hide(subset=['Typ','used','Kennung']+self._intern(display_report), axis=1)\
                    .apply(mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
            htmls = dfs.to_html().replace('<table ','<table class="table" ')
            headline = '<h4><strong>'+self.waehrung+' Devisen Konto</strong></h4><p>Die Tabelle zeigt alle echten und unechten Anschaffungen und Ver&auml;usserungen des '+self.waehrung+' Devisen-Kontos</p>'
            return (htmls,headline)
        elif id == 1:
            summary_style = self.getSummary(self.pdReport,'Datum',['Ertrag EUR'],self.hidelistNotDirectErtrag)
            dfs = self.pdReport.style.hide()\
                    .concat(summary_style)\
                    .format({'Datum': "{:%d.%m.%Y}", self.waehrung+'.EUR': "{:.4f}"}, precision=2, decimal=",")\
                    .set_properties(**{'text-align': 'right'}, subset=[self.waehrung+'.EUR','E/A '+self.waehrung,'E/A EUR','Ertrag EUR','Prov. EUR'])\
                    .hide(subset=self.hidelistNotDirectErtrag, axis=0)\
                    .hide(subset=['Typ','Saldo '+self.waehrung,'used','Kennung']+self._intern(self.pdReport), axis=1)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
            htmls = dfs.to_html().replace('<table ','<table class="table" ')
            headline = '<h4><strong>Devisen Direkt-Ertr&auml;ge '+self.waehrung+'</strong></h4><p>Die Ertr&auml;ge aus einem direkten Devisenverkauf (Anlass VD und VE).</p>' 
            return (htmls,headline)
        elif id == 2:
            idx1 = pd.IndexSlice
            slice1 = idx1[self.formAlternate4, :]
            idx2 = pd.IndexSlice
            slice2 = idx2[self.formBold4, :]
            dfs = self.dffifo2.style.hide()\
                    .format({'Ereignis-Datum': "{:%d.%m.%Y}", 'Ertrags-Datum': "{:%d.%m.%Y}",self.waehrung+".EUR zum Ertrags-Datum": "{:.4f}", self.waehrung+".EUR zum Ereignis-Datum": "{:.4f}", 'Haltetage': "{:.0f}"}, precision=2, decimal=",", na_rep='')\
                    .set_properties(**{'text-align': 'right'}, subset=["E/A "+self.waehrung,self.waehrung+".EUR zum Ertrags-Datum","E/A EUR",self.waehrung+".EUR zum Ereignis-Datum","E/A EUR zum Ertrags-Datum",'Saldo Ertrag EUR'])\
                    .set_properties(**{'background-color': 'ghostwhite'}, subset=slice1)\
                    .set_properties(**{'font-weight': 'bold'}, subset=slice2)\
                    .hide(subset=self.hidelistDirectErtrag, axis=0)\
                    .hide(subset=['id'], axis=1)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
            htmls = dfs.to_html().replace('<table ','<table class="table" ')
            headline = '<h4><strong>Fifo &Uuml;bersicht Devisen Ertr&auml;ge '+self.waehrung+' bei einem Wertpapier-Kauf</strong></h4><p>Die Tabelle zeigt zum Wertpapier-Kauf mit Devisenertrag die chronologische Fifo Zuordnungen der einzeln zugeordneten Devisen Ertr&auml;ge in einer Farbgruppe.</p>' 
            return (htmls,headline)
        elif id == 3:
            idx = pd.IndexSlice
            slice_ = idx[self.formAlternate5, :]
            dfs = self.dffifo1.style.hide()\
                    .format({'Ereignis-Datum': "{:%d.%m.%Y}", self.waehrung+".EUR bei Erwerb": "{:.4f}", self.waehrung+".EUR zum Ereignis-Datum": "{:.4f}", 'Haltetage': "{:.0f}"}, precision=2, decimal=",", na_rep='')\
                    .set_properties(**{'text-align': 'right'}, subset=["Saldo "+self.waehrung,"E/A "+self.waehrung,self.waehrung+".EUR zum Ereignis-Datum","E/A EUR",self.waehrung+".EUR bei Erwerb","EUR zum Ereignis-Datum","Ertrag EUR"])\
                    .set_properties(**{'background-color': 'ghostwhite'}, subset=slice_)\
                    .hide(subset=['id'], axis=1)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])

            htmls = dfs.to_html().replace('<table ','<table class="table" ')
            headline = '<h4><strong>Fifo Saldo &Uuml;bersicht je '+self.waehrung+' Erwerb</strong></h4><p>Die Tabelle zeigt zu jedem '+self.waehrung+' Erwerb (Kauf oder Einnahme) nachfolgend die chronologische Fifo Zuordnungen mit '+self.waehrung+' Verkauf oder Ausgabe zusammengefasst in einer Farbgruppe.</p>' 
            return (htmls,headline)

    def _getHTMLAbr():
        dfs = mainReport.data.st3.style.hide()\
                .apply(mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
        htmls = dfs.to_html().replace('<table ','<table class="table" ')
        headline = '<h4><strong>Devisen Anlass Abk&uuml;rzungen</strong></h4>'
        return (htmls,headline)
