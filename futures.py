import pandas as pd
import numpy as np
from datetime import date, datetime, timedelta
from mainreport import mainReport
from securities import securitiesReport
from splits import splits
import depot

dbgSym = '___None___'



class termingeschaeftReport(mainReport):
    def __init__(self):
        super().__init__()
        self.ertragsRelevant = True
        self.devisenRelevant = True
        self.Termingeschaeft = True
        self.transactiontype = None
        self.depot = depot.depot()
        self.transactiontype = 'Futures'
        self.typ = 'T'
        self.rcsum = False

                
    def getErtrag(self, row):
        if str(row['Nennwert']) != 'nan' and str(row['Basis']) != 'nan':
            if row['Code'].find('C') >= 0:
                return float(row['Nennwert'])+float(row['Basis'])
            else:
                return 0.0
        else:
            mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltigen Ertrag',row['Tid'])
            return 0.0

    def getSymbol(self,symbol):
        
        
        
        return symbol

    def ertragsText(self):
        return "Ertr&auml;ge aus "

    def prepareReport(self,year):   
        
        st = ''
        count = 0
        for index, row in mainReport.transactions.iterrows():
            if row['info_type'] == 'Data' and row['DataDiscriminator'] == 'Order':
                y = int(row['Datum'].strftime("%Y"))
                if y != year:
                    continue
                if row['Vermoegenswertkategorie'] == self.transactiontype :
                    dt = row['Datum'].strftime("%d.%m.%Y")
                    menge = float(row['Menge'])
                    sym = self.getSymbol(row['Symbol'])
                    ea = float(row['Nennwert'])
                    code = row['Code']
                    prov = round(float(row['Prov./Gebuehr']),2)
                    waehrung = row['Waehrung']
                    rate = row['EURrate']
                    if pd.isna(rate):
                        mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltiges Datum',row['Tid'])
                        ea_EUR = 0
                    else:
                        ea_EUR = round((ea+prov) * row['EURrate'],2)                       
                        st = ''
                        route = self.depot.tradeRoute(sym, menge, code)
                        if route == 'close':
                            (ertragFremdWaehrung,ertrag,openInfo) = self.depot.close(sym,menge,ea,ea_EUR,row['Datum'],prov,waehrung,self,row['Tid'],row['Kurs Basis'],code)
                        elif route == 'open':
                            st = 'EO' 
                            self.depot.open(sym,menge,ea,ea_EUR,row['Datum'],prov,waehrung,self,row['Tid'],row['Kurs Basis'],code)
                        
    def recalcSum(self):
        self.rcsum = True
        self.ertrag = 0.0
        pruefsum = 0.0
        f_transaktion = 0.0
        f_index = -1
        f_first = -1
        f_sym = None
        tradeertrag = 0
        aktienReport = mainReport.reports['Aktien']
        menge = 0
        for index, row in self.pdReport.iterrows():
            ertrag = row['Gesamt Ertrag (EUR)']
            self.ertrag += ertrag

                                     
    def createDetailedReport(self):
        if mainReport.transactions.empty:
            return
        
        rep = {'Typ':[],'Tid':[],'Symbol':[],'W&auml;hrung':[],'Datum':[],'Menge':[],'Ertrag':[],'Prov.':[],'IB Code':[],'Kenn.':[],'E/A':[],'E/A (EUR)':[],'Ertrag (EUR)':[],'Devisen Ertrag (EUR)':[],'Gesamt Ertrag (EUR)':[], 'EURrate':[] }
        lastColoring = True
        self.fColoring = []
        st = ''
        count = 0
        lastSymbol = ''
        for index, row in mainReport.transactions.iterrows():
            if row['info_type'] == 'Data' and row['Vermoegenswertkategorie'] == self.transactiontype and row['DataDiscriminator'] == 'Order':
                y = int(row['Datum'].strftime("%Y"))
                if y != mainReport.year:
                    continue
                
                if self.ertrag == None:
                    self.ertrag = 0.0
                rep['Typ'].append(self.name)
                rep['Tid'].append(row['Tid'])
                sym = self.getSymbol(row['Symbol'])
                if sym != lastSymbol:
                    lastSymbol = sym
                    lastColoring = not lastColoring
                self.fColoring.append(lastColoring)
                rep['Symbol'].append(sym)
                waehrung = row['Waehrung']
                rep['W&auml;hrung'].append(waehrung)
                dt = row['Datum'].strftime("%d.%m.%Y")
                rep['Datum'].append(dt)
                menge = float(row['Menge'])
                prov = round(float(row['Prov./Gebuehr']),2)
                ea = float(row['Nennwert'])+prov
                rep['Menge'].append(menge)
                rep['E/A'].append(ea)                
                if pd.isna(row['EURrate']):
                    mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltiges Datum',row['Tid'])
                    ea_EUR = 0.0
                    rate = 0.0
                else:
                    ea_EUR = round(ea * row['EURrate'],2)
                    rate = row['EURrate']
                rep['EURrate'].append(rate)
                rep['E/A (EUR)'].append(ea_EUR)                                
                rep['Prov.'].append(prov)
                code = row['Code']
                if code.find(';')>=0:
                    codes = code.strip().split(';')
                    mainReport.codes.extend(codes)
                else:
                    mainReport.codes.append(code.strip())
                rep['IB Code'].append(code)
                st = ''
                ertrag = 0.0
                ertragFremdWaehrung = 0.0
                
                route = self.depot.tradeRoute(sym, menge, code)
                if route == 'close':
                    st = 'GO' 
                    (ertragFremdWaehrung,ertrag,openInfo) = self.depot.close(sym,menge,ea,ea_EUR,row['Datum'],prov,waehrung,self,row['Tid'],row['Kurs Basis'],code)
                    
                    if openInfo != None:
                        for oi in openInfo:
                            (odate,oname,omenge,op1,op2,oprov) = oi
                            if odate!=0 and odate.year < mainReport.year:
                                self.fColoring.append(lastColoring)
                                pos = len(rep['Typ'])-1
                                rep['Typ'].insert(pos,self.name)
                                rep['Symbol'].insert(pos,oname)
                                rep['W&auml;hrung'].insert(pos,row['Waehrung'])
                                rep['Datum'].insert(pos,odate.strftime("%d.%m.%Y"))
                                rep['Menge'].insert(pos,omenge)
                                rep['E/A'].insert(pos,op1)
                                rep['E/A (EUR)'].insert(pos,op2)
                                rep['Prov.'].insert(pos,oprov)
                                rep['EURrate'].insert(pos, mainReport.devisenKonten[row['Waehrung']].currency.getEURRate(odate))
                                rep['IB Code'].insert(pos,'O')
                                rep['Kenn.'].insert(pos,'WKi')
                                rep['Devisen Ertrag (EUR)'].insert(pos,0.0)
                                rep['Gesamt Ertrag (EUR)'].insert(pos,0.0)
                                rep['Ertrag (EUR)'].insert(pos,0.0)
                                rep['Ertrag'].insert(pos,0.0)
                                rep['Tid'].insert(pos,mainReport.getFreeID(odate))
                                
                    else:
                        ertragFremdWaehrung = 0
                        
                        
                        
                elif route == 'open':
                    st = 'EO' 
                    self.depot.open(sym,menge,ea,ea_EUR,row['Datum'],prov,waehrung,self,row['Tid'],row['Kurs Basis'],code)
                rep['Kenn.'].append(st)
                
                if ertrag == None:
                    ertrag = 0
                if abs(ertrag)>100000:
                    if ertrag>0:
                        t = "Gewinn"
                    else:
                        t = "Verlust"
                    tid = row["Tid"]
                    
                    print(f'sehr hoher {t} in Transaktion {tid} {ertrag}€')
                    raise ValueError('syserr: todo')
                rep['Ertrag (EUR)'].append(ertrag)
                self.ertrag += ertrag
                rep['Gesamt Ertrag (EUR)'].append(ertrag)
                rep['Devisen Ertrag (EUR)'].append(0.0)
                rep['Ertrag'].append(ertragFremdWaehrung)
            count += 1
        self.pdReport = pd.DataFrame(rep)
        if len(self.pdReport.index) > 0:
            mainReport.abr = True
        

    def formFuture(self,s,props):
        return np.where(self.fColoring, props, '')

    def getHTML(self):
        if self.ertrag != None:
            summary_style = self.getSummary(self.pdReport.fillna(0.0),'Symbol',['E/A (EUR)','Gesamt Ertrag (EUR)','Devisen Ertrag (EUR)']) 
            dfs = self.pdReport.fillna('').style.format(precision=2, decimal=",")\
                    .set_properties(**{'text-align': 'right'}, subset=['Menge','E/A','E/A (EUR)','Ertrag','Prov.','Devisen Ertrag (EUR)','Gesamt Ertrag (EUR)'])\
                    .concat(summary_style)\
                    .hide()\
                    .hide(subset=['Typ','EURrate'], axis=1)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])\
                    .apply(self.formFuture, props='background-color:ghostwhite', axis=0)
            htmls = dfs.to_html().replace('<table ','<table class="table" ')
        else:
            htmls = None
        headline = '<h4><strong>' + self.name + '</strong></h4>'
        return (htmls,headline)


    def getTransactions(self):
        margin = 0.2
        if not self.transactions.empty:
            return self.transactions
        if self.ertrag == None:
            return self.transactions
        transactions = self.pdReport[['Datum','Gesamt Ertrag (EUR)']].copy()
        lastsymbol = None
        for index, row in self.pdReport.iterrows():
            if 'E/A' not in row or str(row['E/A']) == "nan":
                
                symbol = row['Symbol']
                if symbol != lastsymbol:
                    lastsymbol = symbol
                    balance = 0
                    smenge = 0
                    tmenge = 0
                code = row['IB Code']        
                symitems = symbol.split()
                menge = row['Menge']
                ertrag = row['Gesamt Ertrag (EUR)']
                cf = 0
                if len(symitems) == 4:
                    strikeprice = float(symitems[2])
                    balance += ertrag               
                    if balance < 0:
                        cf = abs(balance)
                        balance = 0
                    smenge += menge
                    if code.find('C')>=0:
                        if smenge == 0:
                            tmenge = menge
                        else:                            
                            if code.find('O')>=0:
                                tmenge = menge + tmenge
                                cf -= strikeprice * 100.0 * abs(smenge) * row.EURrate * margin
                            else:
                                tmenge = menge
                        cf += strikeprice * 100.0 * abs(tmenge) * row.EURrate * margin
                    elif code.find('O')>=0:                    
                        cf -= strikeprice * 100.0 * abs(menge) * row.EURrate * margin
            else:
                cf = row['E/A'] * row.EURrate
            transactions.at[index,'E/A (EUR)'] = cf
        self.transactions = transactions
        return transactions


class futuresReport(termingeschaeftReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'Futures'
