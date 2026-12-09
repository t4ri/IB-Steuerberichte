import pandas as pd
import numpy as np
from datetime import date, datetime, timedelta
from mainreport import mainReport
from splits import splits
import depot
            
dbgSym = '___None___'


class securitiesReport(mainReport):
    
    def __init__(self):
        super().__init__()
        self.transactiontype = None
        self.depot = depot.depot()   
        self.coloring = []
        self.ertragsRelevant = True
        self.devisenRelevant = True
        self.typ = 'W'
        self.preReporting = True

    def getSymbol(self,symbol):
        if symbol[-1] == '%':
            ls = symbol.rfind(' ')
            if ls >= 0:
                return symbol[0:ls]
        return symbol

    def prepareReport(self,year):   
        if not self.preReporting:
            return
        splits = {}
        
        for index, row in mainReport.transactions.iterrows():
            if row['info_type'] == 'Data' and row['DataDiscriminator'] == 'Order':
                y = int(row['Datum'].strftime("%Y"))
                if y != year:
                    continue
                if row['Vermoegenswertkategorie'] == self.transactiontype :
                    dt = row['Datum'].strftime("%d.%m.%Y")
                    menge = float(row['Menge'])
                    sym = self.getSymbol(row['Symbol'])
                    ea = float(self.getErloes(row))+float(row['Prov./Gebuehr'])
                    if row['split'] != None:
                        split = row['split']
                        if sym == dbgSym:
                            print('findSplit',row.to_dict())
                        for dat in split:
                            if dat < row['Datum']:
                                self.depot.setSplit(sym,dat,split[dat])
                            else:
                                splits[sym] = split
                    if pd.isna(row['EURrate']):
                        mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltiges Datum',row['Tid'])
                        ea_EUR = 0
                    else:
                        ea_EUR = round(ea * row['EURrate'],2)
                        code = row['Code']
                        prov = round(float(row['Prov./Gebuehr']),2)
                        route = self.depot.tradeRoute(sym, menge, code)
                        if route == 'open':
                            self.depot.open(sym,menge,ea,ea_EUR,row['Datum'],prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
                        elif route == 'close':
                            self.depot.close(sym,menge,ea,ea_EUR,row['Datum'],prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
        for s in splits:
            split = splits[s]
            for dat in split:
                y = int(dat.strftime("%Y"))
                if y <= year:
                    self.depot.setSplit(s,dat,split[dat])
        
    def _form(self,s,props):
        return np.where(self.coloring, props, '')

    def getErloes(self,row):
        return row['Erloes']

    def createDetailedReport(self):
        if mainReport.transactions.empty:
            return

        
        rep = {'Typ':[],'Tid':[],'Symbol':[],'W&auml;hrung':[],'Datum':[],'Menge':[],'Prov.':[],'IB Code':[],'Kenn.':[],'E/A':[],'Ertrag':[],'E/A (EUR)':[],'Ertrag (EUR)':[],'Devisen Ertrag (EUR)':[],'Gesamt Ertrag (EUR)':[] }
        tradeErtrag = 0.0
        prevst = ''
        self.handelVorjahre = []
        lastColoring = True
        st = ''
        skip = True
        count = 0
        for index, row in mainReport.transactions.iterrows():
            if row['info_type'] == 'Data' and row['Vermoegenswertkategorie'] == self.transactiontype and row['DataDiscriminator'] == 'Order':
                y = int(row['Datum'].strftime("%Y"))
                if y != mainReport.year:
                    continue
                
                if self.ertrag == None:
                    self.ertrag = 0.0
                self.coloring.append(lastColoring)
                rep['Typ'].append(self.name)
                rep['Tid'].append(row['Tid'])
                sym = self.getSymbol(row['Symbol'])
                rep['Symbol'].append(sym)
                waehrung = row['Waehrung']
                rep['W&auml;hrung'].append(waehrung)
                dt = row['Datum'].strftime("%d.%m.%Y")
                rep['Datum'].append(dt)
                menge = float(row['Menge'])
                rep['Menge'].append(menge)
                prov = round(float(row['Prov./Gebuehr']),2)                
                ea = float(self.getErloes(row))+prov
                rep['E/A'].append(ea)      
                if pd.isna(row['EURrate']):
                    mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltiges Datum',row['Tid'])
                    ea_EUR = 0.0
                    prov_EUR = 0.0
                    rate = 0.0
                else:
                    ea_EUR = round(ea * row['EURrate'],2)
                    prov_EUR = round(prov * row['EURrate'],2)
                    rate = row['EURrate']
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
                closeertrag = None               
                
                route = self.depot.tradeRoute(sym, menge, code)
                if route == 'close':
                    (ertragFremdWaehrung,closeertrag,openInfo) = self.depot.close(sym,menge,ea,ea_EUR,row['Datum'],\
                                                                                  prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
                    
                    if code.find('Wertlos') >= 0:
                        if openInfo != None:
                            m = 0
                            for oi in openInfo: 
                                (odate,oname,omenge,op1,op2,oprov) = oi
                                m += omenge
                            if m>0:
                                pos = len(rep['Typ'])-1
                                rep['Menge'][pos] = m
                        closeertrag = ea
                        ertragFremdWaehrung = 0
                        prevst = ''
                        
                    elif openInfo != None:
                        for oi in openInfo: 
                            (odate,oname,omenge,op1,op2,oprov) = oi
                            if odate!=0 and odate.year < mainReport.year:
                                self.coloring.append(lastColoring)
                                pos = len(rep['Typ'])-1
                                rep['Typ'].insert(pos,self.name)
                                rep['Symbol'].insert(pos,oname)
                                rep['W&auml;hrung'].insert(pos,row['Waehrung'])
                                rep['Datum'].insert(pos,odate.strftime("%d.%m.%Y"))
                                rep['Menge'].insert(pos,omenge)
                                rep['E/A'].insert(pos,op1)
                                rep['E/A (EUR)'].insert(pos,op2)
                                rep['Prov.'].insert(pos,oprov)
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
                    self.depot.open(sym,menge,ea,ea_EUR,row['Datum'],prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
                    if menge <0:
                        st = 'WV' 
                    else:
                        st = 'WK' 
                if menge>0:
                    st = 'WK' 
                else:
                    st = 'WV' 
                    if closeertrag == None:
                        if prevst == '':
                            if code.find('C') >= 0:
                                self.handelVorjahre.append(count-1)
                                if self.preReporting:
                                    st = 'WVLo' 
                                            
                                    mainReport.setCustomerInfo('Zugeh&ouml;rigen Wertpapierkauf nicht gefunden, deshalb keine M&ouml;glichkeit zur Ertragsbestimmung, Tabellen-Kennung WVLo',row['Tid'])
                                else:
                                    st = 'WVL' 
                        else:
                            st = 'WVL' 
                    elif prevst == '':                                
                        st = 'WVL' 
                        if code.find('Wertlos') >= 0:
                            st = "WA"
                    else:
                        st = 'WV' 
                if closeertrag != None:
                    ertrag = closeertrag     
                else:
                    ertrag = 0.0
                rep['Kenn.'].append(st)
                prevst = st 
                if abs(ertrag)>100000:
                    raise ValueError('syserr: unnormal win '+row['Tid'])
                rep['Ertrag (EUR)'].append(ertrag)
                self.ertrag += ertrag
                rep['Gesamt Ertrag (EUR)'].append(ertrag)
                rep['Devisen Ertrag (EUR)'].append(0.0)
                rep['Ertrag'].append(ertragFremdWaehrung)
            elif row['info_type'] == 'SubTotal' and row['Vermoegenswertkategorie'] == self.transactiontype :
                prevst = ''
                lastColoring = not lastColoring
            count += 1
        self.pdReport = pd.DataFrame(rep)
        if len(self.pdReport.index) > 0:
            mainReport.abr = True
        

    def getHTML(self,id=0):       
        if id==0:
            if self.ertrag != None and not self.pdReport.empty:
                hideset = ['Typ']
                if 'Nennwert' in self.pdReport.head():
                    hideset.append('Nennwert')
                summary_style = self.getSummary(self.pdReport,'Symbol',['E/A (EUR)','Devisen Ertrag (EUR)',\
                                                                        'Ertrag (EUR)','Gesamt Ertrag (EUR)']) 
                dfs = self.pdReport.style.format(precision=2, decimal=",")\
                        .set_properties(**{'text-align': 'right'}, subset=['Menge','Prov.','E/A','Devisen Ertrag (EUR)',\
                                                                           'E/A (EUR)','Ertrag (EUR)','Gesamt Ertrag (EUR)'])\
                        .concat(summary_style)\
                        .hide()\
                        .hide(subset=hideset, axis=1)\
                        .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])\
                        .apply(self._form, props='background-color:ghostwhite', axis=0)
                htmls = dfs.to_html().replace('<table ','<table class="table" ')
            else:
                htmls = None
            headline = '<h4><strong>' + self.name + '</strong></h4>'
            return (htmls,headline)



class anleihenReport(securitiesReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'Anleihen'

    def getSummaryText(self):
        return 'Anleihen Ertrag'

    def renditeDetails(self):
        return None

    
class treasuryBillsReport(securitiesReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'Treasury Bills'

    def getSummaryText(self):
        return 'Treasury Bills Ertrag'
    

class usschatzanweisungReport(securitiesReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'US-Schatzanweisung'

    def getSummaryText(self):
        return 'Ertrag aus US-Schatzanweisungen'

class optionsscheineReport(securitiesReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'Optionsscheine'

    def getSummaryText(self):
        return 'Ertrag aus Optionsscheinen'


class cfdReport(securitiesReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'CFDs'
        self.devisenBasis = 'Ertrag'
        self.preReporting = False

    def getSummaryText(self):
        return 'Ertrag aus CFDs'
        
    def getErloes(self,row):
        return row['Nennwert']

    def createDetailedReport(self):
        if mainReport.transactions.empty:
            return
        super().createDetailedReport()
        self.pdReport.insert(loc=8, column='Nennwert', value=self.pdReport['E/A'].values)

    def getHTML(self,id=0):       
        if id==0:
            if self.ertrag != None:
                summary_style = self.getSummary(self.pdReport,'Symbol',['E/A (EUR)','Devisen Ertrag (EUR)',\
                                                                        'Ertrag (EUR)','Gesamt Ertrag (EUR)']) 
                dfs = self.pdReport.style.format(precision=2, decimal=",")\
                        .set_properties(**{'text-align': 'right'}, subset=['Menge','Prov.','Nennwert','Devisen Ertrag (EUR)',\
                                                                           'Ertrag (EUR)','Gesamt Ertrag (EUR)'])\
                        .concat(summary_style)\
                        .hide()\
                        .hide(subset=['Typ','E/A (EUR)','E/A'], axis=1)\
                        .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])\
                        .apply(self._form, props='background-color:ghostwhite', axis=0)
                htmls = dfs.to_html().replace('<table ','<table class="table" ')
            else:
                htmls = None
            headline = '<h4><strong>' + self.name + '</strong></h4>'
            return (htmls,headline)

class forexcfdReport(cfdReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'Forex-CFDs'

    def getSummaryText(self):
        return 'Ertrag aus Forex-CFDs'
        



class stockReport(securitiesReport):

    def __init__(self):
        super().__init__()
        self.ertragAktienLeerverkauf = None   
        self.gewinnAktien = None
        self.verlustAktien = None
        self.gewinnETF = None
        self.verlustETF = None
        self.gewinnUnbekannt = None
        self.verlustUnbekannt = None
        
        
        self.devisenErtrag = None
        
        self.devisenErtragInnerhalb = None
        self.transactiontype = 'Aktien'
        self.typ = 'A'


    def getSymbol(self,symbol):
        return symbol

    def prepareReport(self,year):    
        self.prepareSplits(year)
        super().prepareReport(year)
        

    def prepareSplits(self,year): 
        if mainReport.transactions.empty:
            return
        
        last_date_year = datetime.strptime('31.12.'+str(year), '%d.%m.%Y').date()
        first_date_year = datetime.strptime('01.01.'+str(year), '%d.%m.%Y').date()
        last_sym = None
        sp = None
        for index, row in mainReport.transactions.iterrows():
            if row['info_type'] == 'Data' and row['DataDiscriminator'] == 'Order':
                if row['Vermoegenswertkategorie'] == self.transactiontype :
                    datum = row['Datum']                    
                    sym = self.getSymbol(row['Symbol'])
                    code = row['Code']
                    if code.find('C') >= 0:
                        first_date = first_date_year
                        last_date = datum                           
                    else:
                        first_date = datum
                        last_date = last_date_year
                    sp = splits.getSplit(sym,first_date,last_date)
                    if year < mainReport.year and sp != None:
                        mainReport.transactions.at[index,'split'] = sp
                        if sym == dbgSym:
                            print('setSplit ',index,mainReport.transactions.loc[index].to_dict())
                    elif year == mainReport.year and sp != None and code.find('C') >= 0:
                        mainReport.transactions.at[index,'split'] = sp
                        if sym == dbgSym:
                            print('setSplit ',index,mainReport.transactions.loc[index].to_dict())                            


    def createDetailedReport(self):
        if mainReport.transactions.empty:
            return
        self.prepareSplits(mainReport.year)
        rep = {'Typ':[],'Tid':[],'Symbol':[],'Art':[],'W&auml;hrung':[],'Datum':[],'Menge':[],'Prov.':[],'E/A':[],'Ertrag':[],'E/A (EUR)':[],'Ertrag (EUR)':[],'Devisen Ertrag (EUR)':[],'IB Code':[],'Kenn.':[],'Gesamt Ertrag (EUR)':[] }
        prevst = 0.0
        self.handelVorjahre = []
        self.ertrag = 0.0
        self.ertragAktienLeerverkauf = 0.0
        self.gewinnAktien = 0.0
        self.verlustAktien = 0.0
        self.gewinnETF = 0.0
        self.verlustETF = 0.0
        self.gewinnUnbekannt = 0.0
        self.verlustUnbekannt = 0.0
        self.devisenErtrag = 0.0
        self.devisenErtragInnerhalb = 0.0
        lastColoring = True
        st = ''
        skip = True
        count = 0
        for index, row in mainReport.transactions.iterrows():
            if row['info_type'] == 'Data' and row['Vermoegenswertkategorie'] == 'Aktien' and row['DataDiscriminator'] == 'Order':
                y = int(row['Datum'].strftime("%Y"))
                if y != mainReport.year:
                    continue
                
                self.coloring.append(lastColoring)
                rep['Typ'].append(self.name)
                rep['Tid'].append(row['Tid'])
                sym = row['Symbol']
                rep['Symbol'].append(sym)
                sart = splits.getType(sym)
                rep['Art'].append(sart)
                rep['W&auml;hrung'].append(row['Waehrung'])
                dt = row['Datum'].strftime("%d.%m.%Y")
                rep['Datum'].append(dt)
                menge = float(row['Menge'])
                rep['Menge'].append(menge)
                prov = round(float(row['Prov./Gebuehr']),2)
                ea = float(row['Erloes'])+prov
                rep['E/A'].append(ea)                
                if pd.isna(row['EURrate']):
                    mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltiges Datum',row['Tid'])
                    ea_EUR = 0.0
                else:
                    ea_EUR = round(ea * row['EURrate'],2)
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
                ncount = 0
                splitval = 0
                if row['split'] != None:
                    split = row['split']
                    
                    for dat in split:
                        splitval = split[dat]
                        ncount = self.depot.setSplit(sym,dat,splitval)
                route = self.depot.tradeRoute(sym, menge, code)
                if route == 'close':
                    (ertragFremdWaehrung,ertrag,openInfo) = self.depot.close(sym,menge,ea,ea_EUR,row['Datum'],prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
                    
                    if code.find('Wertlos') >=0:
                        if openInfo != None:
                            m = 0
                            for oi in openInfo: 
                                (odate,oname,omenge,op1,op2,oprov) = oi
                                m += omenge
                            if m>0:
                                pos = len(rep['Typ'])-1
                                rep['Menge'][pos] = m
                                menge = m
                        ertrag = ea
                        ertragFremdWaehrung = 0
                        
                        
                    elif openInfo != None:
                        for oi in openInfo: 
                            (odate,oname,omenge,op1,op2,oprov) = oi
                            if odate!=0 and odate.year < mainReport.year:
                                if ncount > 0:
                                    split = row['split']
                                    for dat in split:
                                        omenge = omenge / split[dat]
                                pos = len(rep['Typ'])-1
                                self.coloring.append(lastColoring)
                                rep['Typ'].insert(pos,self.name)
                                rep['Symbol'].insert(pos,oname)
                                rep['Art'].insert(pos,splits.getType(oname))
                                rep['W&auml;hrung'].insert(pos,row['Waehrung'])
                                rep['Datum'].insert(pos,odate.strftime("%d.%m.%Y"))
                                rep['Menge'].insert(pos,omenge)
                                rep['E/A'].insert(pos,op1)
                                rep['E/A (EUR)'].insert(pos,op2)
                                rep['Prov.'].insert(pos,oprov)
                                rep['IB Code'].insert(pos,'O')
                                rep['Kenn.'].insert(pos,'AI')
                                rep['Devisen Ertrag (EUR)'].insert(pos,0.0)
                                rep['Gesamt Ertrag (EUR)'].insert(pos,0.0)
                                rep['Ertrag (EUR)'].insert(pos,0.0)
                                rep['Ertrag'].insert(pos,0.0)
                                rep['Tid'].insert(pos,mainReport.getFreeID(odate))
                    else:
                        ertragFremdWaehrung = 0
                elif route == 'open':
                    self.depot.open(sym,menge,ea,ea_EUR,row['Datum'],prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
                    if menge <0:
                        st = 'LV' 
                    else:
                        st = 'AK' 
                if ncount > 0 :
                    
                    pos = len(rep['Typ'])-1
                    self.coloring.append(lastColoring)
                    rep['Typ'].insert(pos,self.name)
                    rep['Symbol'].insert(pos,sym)
                    rep['Art'].insert(pos,splits.getType(sym))
                    rep['W&auml;hrung'].insert(pos,row['Waehrung'])
                    rep['Datum'].insert(pos,dat.strftime("%d.%m.%Y"))
                    rep['Menge'].insert(pos,ncount)
                    rep['E/A'].insert(pos,0.0)
                    rep['E/A (EUR)'].insert(pos,0.0)
                    rep['Prov.'].insert(pos,0.0)
                    rep['IB Code'].insert(pos,'--')
                    rep['Kenn.'].insert(pos,'Split '+str(splitval))
                    rep['Devisen Ertrag (EUR)'].insert(pos,0.0)
                    rep['Gesamt Ertrag (EUR)'].insert(pos,0.0)
                    rep['Ertrag (EUR)'].insert(pos,0.0)
                    rep['Ertrag'].insert(pos,0.0)
                    rep['Tid'].insert(pos,mainReport.getFreeID(odate))
                    print('sys: split',sym,splitval)
                if menge>0:
                        if ertrag is None:
                            self.handelVorjahre.append(count-1)
                            ertrag = 0
                            st = 'GSLo' 
                                    
                            mainReport.setCustomerInfo('Zugeh&ouml;rige Er&ouml;ffnung nicht gefunden, deshalb keine M&ouml;glichkeit zur Ertragsbestimmung, Tabellen-Kennung GSLo',row['Tid'])
                        elif abs(ertrag) > 0 and route == 'close':
                            st = 'GSA' 
                            self.ertragAktienLeerverkauf += ertrag
                        elif ertrag == 0 and route == 'close':
                            st = 'AK' 
                            
                else:                   
                    if ertrag == None:      
                        self.handelVorjahre.append(count-1)
                        ertrag = 0
                        st = 'AVLo' 
                                
                        mainReport.setCustomerInfo('Zugeh&ouml;rigen Aktienkauf nicht gefunden, deshalb keine M&ouml;glichkeit zur Ertragsbestimmung, Tabellen-Kennung AVLo',row['Tid'])
                    else:
                        st = 'AV' 
                        if code.find('Wertlos') >=0:
                            st = "WA"
                        if ertrag>0:
                            if sart == "Aktie":
                                self.gewinnAktien += ertrag
                            elif sart == "ETF":
                                self.gewinnETF += ertrag
                            else:
                                self.gewinnUnbekannt += ertrag
                        else:
                            if sart == "Aktie":
                                self.verlustAktien += ertrag
                            elif sart == "ETF":
                                self.verlustETF += ertrag
                            else:
                                self.verlustUnbekannt += ertrag

                if len(st) == 0:
                    print("sys: ",row.to_dict())
                    raise ValueError('syserr: todo ')
                rep['Kenn.'].append(st)
                prevst = st 
                
                rep['Ertrag (EUR)'].append(ertrag)
                self.ertrag += ertrag
                rep['Gesamt Ertrag (EUR)'].append(ertrag)
                rep['Devisen Ertrag (EUR)'].append(0.0)
                rep['Ertrag'].append(ertragFremdWaehrung)
            elif row['info_type'] == 'SubTotal' and row['Vermoegenswertkategorie'] == 'Aktien' :
                prevst = 0
                lastColoring = not lastColoring
            count += 1
        self.pdReport = pd.DataFrame(rep)
        
        self.pdReport.insert(self.pdReport.columns.get_loc('Devisen Ertrag (EUR)')+1,
                             'davon innerhalb Jahresfrist (EUR)', 0.0)
        if len(self.pdReport.index) > 0:
            mainReport.abr = True
        if not getattr(mainReport, 'vorjahreslauf', False):
            splits.save()
        
   
    def recalcSum(self):
        self.gewinnAktien = 0
        self.verlustAktien = 0
        self.gewinnETF = 0
        self.verlustETF = 0
        self.gewinnUnbekannt = 0
        self.verlustUnbekannt = 0
        self.ertragAktienLeerverkauf = 0
        self.ertrag = 0
        self.devisenErtrag = 0
        self.devisenErtragInnerhalb = 0
        for index, row in self.pdReport.iterrows():
            gesamt = row['Gesamt Ertrag (EUR)']
            devisen = row['Devisen Ertrag (EUR)']
            if pd.isna(devisen):
                devisen = 0.0
            
            ertrag = gesamt - devisen
            sart = row['Art']
            self.ertrag += gesamt
            self.devisenErtrag += devisen
            innerhalb = row['davon innerhalb Jahresfrist (EUR)'] if 'davon innerhalb Jahresfrist (EUR)' in row else 0.0
            if not pd.isna(innerhalb):
                self.devisenErtragInnerhalb += innerhalb
            if ertrag>0:
                if sart == "Aktie":
                    self.gewinnAktien += ertrag
                elif sart == "ETF":
                    self.gewinnETF += ertrag
                else:
                    self.gewinnUnbekannt += ertrag
            else:
                if sart == "Aktie":
                    self.verlustAktien += ertrag
                elif sart == "ETF":
                    self.verlustETF += ertrag
                else:
                    self.verlustUnbekannt += ertrag
            if row['Kenn.'] == 'GSA':
                self.ertragAktienLeerverkauf += ertrag
                
    def getHTML(self,id=0):       
        if id==0:
            if self.ertrag != None and not self.pdReport.empty:
                summary_style = self.getSummary(self.pdReport,'Symbol',['E/A (EUR)','Devisen Ertrag (EUR)','davon innerhalb Jahresfrist (EUR)',\
                                                                        'Ertrag (EUR)','Gesamt Ertrag (EUR)']) 
                dfs = self.pdReport.style.format(precision=2, decimal=",")\
                        .set_properties(**{'text-align': 'right'}, subset=['Menge','Prov.','E/A','Ertrag','Devisen Ertrag (EUR)','davon innerhalb Jahresfrist (EUR)',\
                                                                           'E/A (EUR)','Ertrag (EUR)','Gesamt Ertrag (EUR)'])\
                        .concat(summary_style)\
                        .hide()\
                        .hide(subset=['Typ'], axis=1)\
                        .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])\
                        .apply(self._form, props='background-color:ghostwhite', axis=0)
                htmls = dfs.to_html().replace('<table ','<table class="table" ')
            else:
                htmls = None
            headline = '<h4><strong>Aktien Transaktionen</strong></h4>'
            return (htmls,headline)
