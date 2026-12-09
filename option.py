import pandas as pd
import numpy as np
from datetime import date, datetime, timedelta
from mainreport import mainReport
from securities import securitiesReport
from futures import termingeschaeftReport
from splits import splits
import depot

dbgSym = '___None___'


class optionTypesReport(termingeschaeftReport):

    def __init__(self):
        super().__init__()
        self.ertragsRelevant = True
        self.devisenRelevant = True
        self.transactiontype = None
        self.ertragStillhalter = 0.0
        self.depot = depot.depot()
        self.typ = 'O'

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.ertrag},{self.ertragStillhalter})"

    def prepareReport(self,year):   
        if mainReport.transactions.empty:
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
                    sym = row['Symbol']
                    ea = float(self.getErtrag(row))+float(row['Prov./Gebuehr'])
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

    def getErtrag(self, row):
        if str(row['Erloes']) != 'nan':
            return float(row['Erloes'])                    
        else:
            mainReport.setCustomerInfo('Transaktionen ohne g&uuml;ltigen Ertrag',row['Tid'])
            return 0.0

    def recalcSum(self):
        
        self.rcsum = True
        self.ertragStillhalter = 0.0
        self.ertrag = 0.0
        pruefsum = 0.0
        options_transaktion = 0.0
        options_index = -1
        options_first = -1
        options_sym = None
        tradeertrag = 0
        menge = 0
        typ = None
        stillhalterIndex = None
        aktienReport = mainReport.reports['Aktien']
        for index, row in self.pdReport.iterrows():
            
            ertrag = row['Gesamt Ertrag (EUR)']
            name = row['Symbol']
            eaeur = row['E/A (EUR)']
            ea = row['Ertrag']
            prov = row['Prov.']
            rate = row['EURrate']
            devisen = row['Devisen Ertrag (EUR)']
            
            if row['Kenn.'] != "EOi":
                if abs(round((ea+prov) * rate,2) - eaeur) > 1.00:
                    print('sys: rate error warning',round((ea+prov) * rate,2), eaeur)
                if abs(eaeur + devisen - ertrag) > 1.00:
                    print('sys: sum error warning',index,ea+prov,'*',rate,'=',eaeur,'+',devisen,'=',ertrag,'diff:',ertrag-eaeur-devisen)
            y = int(row['Datum'][-4:])
            typ = row['Kenn.']
            if typ != 'EOi':
                self.ertrag += ertrag
            
            if typ == 'S' or typ == 'SSP' or typ == 'GS' or typ == 'GSV':    
                if stillhalterIndex != row['Stillhalter Startindex']:
                    if stillhalterIndex != None:
                        
                        self.pdReport.at[stillhalterIndex,'Ertrag als Sillhalter (EUR)'] = tradeertrag                
                    stillhalterIndex = row['Stillhalter Startindex']
                    tradeertrag = 0.0                    
                if typ == "GS" and self.pdReport.at[stillhalterIndex,'Kenn.'] == 'EOi':
                    self.pdReport.at[index,'Kenn.'] = 'GSV'
                    typ = 'GSV'
                    stillhalterIndex = None
                if typ == 'GSV': 
                    stillhalterIndex = None
                if stillhalterIndex != None:  
                    tradeertrag += ertrag
                    self.ertragStillhalter += ertrag
                

            if typ == 'EOi':
                self.pdReport.at[index,'Gesamt Ertrag (EUR)'] =  0.0
            else:
                pruefsum += row['Gesamt Ertrag (EUR)']

            if pruefsum != self.ertrag:
                
                
                raise ValueError('syserr: Option Ertragssummen Fehler1 '+row['Tid'])
                                                
            
        if stillhalterIndex != None:
            
            self.pdReport.at[stillhalterIndex,'Ertrag als Sillhalter (EUR)'] = tradeertrag    


    def createDetailedReport(self):
        if mainReport.transactions.empty:
            return
        
        rep = {'Typ':[],'Tid':[],'Symbol':[],'W&auml;hrung':[],'Datum':[],'Zeit':[],'Menge':[],'Ertrag':[],'Prov.':[],'IB Code':[],'Kenn.':[],'E/A (EUR)':[],'Devisen Ertrag (EUR)':[],'Ertrag als Sillhalter (EUR)':[],'Gesamt Ertrag (EUR)':[],'Stillhalter Startindex':[], 'Kauf Startindex':[], 'EURrate':[]}
        tradeErtrag = 0.0
        self.ertrag = None
        self.ertragStillhalter = 0.0
        self.optionColoring = []
        skiplist = []
        lastColoring = True
        lastsym = None
        st = ''
        skip = True
        stillhalterIndex = None
        stillhalterMenge = None
        kaufIndex = None
        kaufMenge = None
        c=0
       
        for index, row in mainReport.transactions.iterrows():
            if index in skiplist:
                skip = True
            elif row['info_type'] == 'Data' and row['DataDiscriminator'] == 'Order':
                if len(str(row['Datum'])) == 10:
                    y = int(row['Datum'].strftime("%Y"))
                    if y == mainReport.year:
                        skip = False
                    if y > mainReport.year:
                        break
                else:
                    skip = True
            if skip:
                continue
            if row['info_type'] == 'Data' and row['Vermoegenswertkategorie'] == self.transactiontype and row['DataDiscriminator'] == 'Order':
                if self.ertrag == None:
                    self.ertrag = 0
                    
                
                rep['Typ'].append(self.name)
                rep['Tid'].append(row['Tid'])
                sym = row['Symbol'].replace('.0','') 
                rep['Symbol'].append(sym)
                if sym != lastsym:
                    lastsym = sym
                    lastColoring = not lastColoring
                self.optionColoring.append(lastColoring)
                rep['W&auml;hrung'].append(row['Waehrung'])
                rep['Datum'].append(row['Datum'].strftime("%d.%m.%Y"))
                rep['Zeit'].append(row['Zeit'])
                menge = int(row['Menge'])
                rep['Menge'].append(menge)
                ertrag = self.getErtrag(row)
                rep['Ertrag'].append(ertrag)
                prov = round(float(row['Prov./Gebuehr']),2)
                ertrag = round(ertrag+prov,2)
                rep['Prov.'].append(prov)
                code = row['Code']
                if code.find(';')>=0:
                    codes = code.strip().split(';')
                    mainReport.codes.extend(codes)
                else:
                    mainReport.codes.append(code.strip())
                rep['IB Code'].append(code)
                ertrageur = round(ertrag * row['EURrate'],2) 
                rep['EURrate'].append(row['EURrate'])
                ea = ertrag
                ea_EUR = ertrageur
                waehrung = row['Waehrung']
                
                
                
                tradeErtrag += ertrageur
                self.ertrag += ertrageur
                st = ''                
   
                route = self.depot.tradeRoute(sym, menge, code)
                if route == 'close':
                    st = ''
                    
                    sp = sym.split()
                    if len(sp[1]) == 7:                                    
                        verfallsdatum = datetime.strptime(sp[1],'%d%b%y').date()
                        ssym = sp[0]
                        value = float(sp[2])
                        
                        sps = splits.getSplit(ssym,mainReport.data.yearinfo[mainReport.year]['startdt'],verfallsdatum,True)
                    else:
                        sps = None
                    if sps != None:
                        
                        for s in sps:
                            factor = sps[s]
                            value = value * factor    
                        
                        ssymOld = ssym + ' ' + sp[1] + ' ' + "{:.1f}".format(value) + ' ' + sp[3]                        
                        idsp = mainReport.transactions.index[mainReport.transactions['Symbol'] == ssymOld]
                        
                        for i in idsp:
                            if i>index:                                            
                                d = mainReport.transactions.iloc[i]['Datum']
                                ti = mainReport.transactions.iloc[i]['Zeit']
                                
                                mainReport.transactions.at[i,'Datum'] = ''
                                mainReport.transactions.at[i,'Zeit'] = ''
                                skiplist.append(i)
                                if len(str(d)) == 10:
                                    y = int(d.strftime("%Y"))
                                    if y == mainReport.year:
                                        pos = c
                                        item = mainReport.transactions.iloc[i]
                                        self.optionColoring.append(lastColoring)
                                        rep['Typ'].insert(pos,self.name)
                                        rep['Symbol'].insert(pos,item['Symbol'])
                                        rep['Tid'].insert(pos,item['Tid'])
                                        rep['W&auml;hrung'].insert(pos,item['Waehrung'])
                                        rep['Datum'].insert(pos,d.strftime("%d.%m.%Y"))
                                        rep['Zeit'].insert(pos,ti)
                                        imenge = int(item['Menge'])
                                        rep['Menge'].insert(pos,imenge)
                                        if imenge <0:
                                            ist = 'SSP' 
                                            if stillhalterIndex == None:
                                                stillhalterIndex = c
                                                stillhalterMenge = imenge * factor
                                            else:
                                                stillhalterMenge += imenge * factor
                                        else:
                                            ist = 'EO' 
                                            if kaufIndex == None:
                                                kaufIndex = c
                                                kaufMenge = imenge * factor
                                            else:
                                                kaufMenge += imenge * factor
                                        iertrag = self.getErtrag(item)
                                        rep['Ertrag'].insert(pos,iertrag)
                                        iertrag = round(iertrag+float(item['Prov./Gebuehr']),2)
                                        iertrageur = round(iertrag * item['EURrate'],2)
                                        self.ertrag += iertrageur
                                        tradeErtrag += iertrageur
                                        
                                        rep['Prov.'].insert(pos,float(item['Prov./Gebuehr']))
                                        rep['EURrate'].insert(pos, item['EURrate'])
                                        rep['IB Code'].insert(pos,item['Code'])
                                        rep['Kenn.'].insert(pos,ist)
                                        rep['Devisen Ertrag (EUR)'].insert(pos,0.0)                                           
                                        rep['Ertrag als Sillhalter (EUR)'].insert(pos,np.nan)
                                        rep['E/A (EUR)'].insert(pos,iertrageur)
                                        rep['Gesamt Ertrag (EUR)'].insert(pos,iertrageur)
                                        rep['Stillhalter Startindex'].insert(pos,stillhalterIndex)
                                        rep['Kauf Startindex'].insert(pos,kaufIndex)
                                        c += 1        
                            
                                                                 
                    delta = 0
                    (ertragFremdWaehrung,closeertrag,openInfo) = self.depot.close(sym,menge,ea,ea_EUR,row['Datum'],\
                                                                                  prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
                    
                    if openInfo != None:
                        for oi in openInfo: 
                            
                            (odate,oname,omenge,oea,oeaeur,oprov) = oi
                            if odate!=0 and odate.year < mainReport.year:
                                self.optionColoring.append(lastColoring)
                                pos = len(rep['Typ'])-1
                                rep['Typ'].insert(pos,self.name)
                                rep['Symbol'].insert(pos,oname)
                                rep['W&auml;hrung'].insert(pos,row['Waehrung'])
                                rep['Datum'].insert(pos,odate.strftime("%d.%m.%Y"))
                                rep['Zeit'].insert(pos,None)
                                rep['Menge'].insert(pos,omenge)
                                if omenge <0:
                                    if stillhalterIndex == None:
                                        stillhalterIndex = pos
                                        stillhalterMenge = omenge
                                    else:
                                        stillhalterMenge += omenge
                                else:
                                    if kaufIndex == None:
                                        kaufIndex = pos
                                        kaufMenge = omenge
                                    else:
                                        kaufMenge += omenge
                                
                                rep['Prov.'].insert(pos,oprov)
                                rep['EURrate'].insert(pos, mainReport.devisenKonten[row['Waehrung']].currency.getEURRate(odate))
                                rep['IB Code'].insert(pos,'O')
                                rep['Kenn.'].insert(pos,'EOi')
                                rep['Devisen Ertrag (EUR)'].insert(pos,0.0)
                                rep['Ertrag als Sillhalter (EUR)'].insert(pos,np.nan)
                                rep['Gesamt Ertrag (EUR)'].insert(pos,oeaeur)
                                iertrag = oea - oprov
                                rep['Ertrag'].insert(pos,iertrag)
                                rep['E/A (EUR)'].insert(pos,oeaeur)
                                self.ertrag += oeaeur
                                tradeErtrag += oeaeur
                                rep['Tid'].insert(pos,mainReport.getFreeID(odate))
                                rep['Stillhalter Startindex'].insert(pos,stillhalterIndex)
                                rep['Kauf Startindex'].insert(pos,kaufIndex)
                                c += 1 
                    else:
                        ertragFremdWaehrung = 0
                        
                    rep['Stillhalter Startindex'].append(stillhalterIndex)
                    if stillhalterIndex != None:
                        st = 'GS'
                        stillhalterMenge += menge
                        
                        if stillhalterMenge >= 0:
                            rep['Ertrag als Sillhalter (EUR)'][stillhalterIndex] = 0.0                                    
                            stillhalterIndex = None
                            if stillhalterMenge > 0:
                                kaufMenge = stillhalterMenge
                                kaufIndex = c
                            stillhalterMenge = None  
                            tradeErtrag = 0
                        
                        
                        
                        
                    rep['Kauf Startindex'].append(kaufIndex)
                    if kaufIndex != None:
                        st = 'GO'
                        kaufMenge += menge
                        
                        if kaufMenge <= 0:
                            kaufIndex = None
                            if kaufMenge < 0:
                                stillhalterMenge = kaufMenge
                                stillhalterIndex = c
                            kaufMenge = None  
                            tradeErtrag = 0                                    
                            
                    if st == '':
                        if menge > 0:
                            st = 'GSV' 
                            mainReport.setCustomerInfo('Glattstellung Stillhaltergesch&auml;ft aus zur&uuml;ckliegenden Jahren, wird als Verlust erfasst, Kennung GSV',row['Tid'])
                        else:
                            st = 'GOL' 
                            mainReport.setCustomerInfo('Glattstellung Optionskauf aus zur&uuml;ckliegenden Jahren ohne Verrechnung der Anschaffungskosten, Kennung GOL',row['Tid'])
            
                elif route == 'open':
                    self.depot.open(sym,menge,ea,ea_EUR,row['Datum'],prov,row['Waehrung'],self,row['Tid'],row['Kurs Basis'],code)
                    if menge <0:
                        st = 'S' 
                        if stillhalterIndex == None:
                            stillhalterIndex = c
                            stillhalterMenge = menge
                        else:
                            stillhalterMenge += menge
                    else:
                        st = 'EO' 
                        if kaufIndex == None:
                            kaufIndex = c
                            kaufMenge = menge
                        else:
                            kaufMenge += menge
                    rep['Stillhalter Startindex'].append(stillhalterIndex)
                    rep['Kauf Startindex'].append(kaufIndex)
                    
                rep['Kenn.'].append(st)
                if abs(ertrag)>100000:
                   mainReport.setCustomerInfo('Transaktionen mit sehr hohem Umsatz, bitte pr&uuml;fen: ',row['Tid'])
                rep['Ertrag als Sillhalter (EUR)'].append(np.nan)
                rep['E/A (EUR)'].append(ea_EUR)
                rep['Gesamt Ertrag (EUR)'].append(ertrageur)
                rep['Devisen Ertrag (EUR)'].append(0.0)
                c+=1
            elif row['info_type'] == 'SubTotal' and row['Vermoegenswertkategorie'] == self.transactiontype :
                tradeErtrag = 0
                stillhalterIndex = None
                stillhalterMenge = None   
                kaufIndex = None
                kaufMenge = None

            
        if self.ertrag != None:
            mainReport.abr = True
        self.pdReport = pd.DataFrame(rep)
        if not getattr(mainReport, 'vorjahreslauf', False):
            splits.save()
            
        
        

    def formOption(self,s,props):
        return np.where(self.optionColoring, props, '')

    def getHTML(self):
        if self.ertrag != None:
            
            summary_style = self.getSummary(self.pdReport.infer_objects(),'Symbol',['Gesamt Ertrag (EUR)','Devisen Ertrag (EUR)','Ertrag als Sillhalter (EUR)']) 
            dfs = self.pdReport.style.format(precision=2, decimal=",", na_rep='')\
                    .set_properties(**{'text-align': 'right'}, subset=['Menge','Ertrag','Prov.','E/A (EUR)','Devisen Ertrag (EUR)','Gesamt Ertrag (EUR)','Ertrag als Sillhalter (EUR)'])\
                    .concat(summary_style)\
                    .hide()\
                    .hide(subset=['Typ','Stillhalter Startindex','Kauf Startindex','EURrate','Zeit'], axis=1)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])\
                    .apply(self.formOption, props='background-color:ghostwhite', axis=0)
            htmls = dfs.to_html().replace('<table ','<table class="table" ')
            
        else:
            htmls = None
        headline = '<h4><strong>' + self.name + '</strong></h4>'
        return (htmls,headline)

    def _renditeDetails(self):
        
        
        menge = None
        year = None
        expirationdate = None
        tradeclosedate = None
        tradeopendate = None
        ertragssumme = 0
        symbolertrag = 0
        umenge = 0
        nextsymbol = None
        underlying = None
        if self.ertrag == None:
            self.renditeList = pd.DataFrame()
            return None
        dataList = {'Name':[], 'Risikobetrag':[], 'Rendite %' : [], 'Rendite % p.a.' :[], 'Open DTE':[], 'Close DTE' : [], 'gehaltene Tage' : [], 'Ertrag (EUR)' : [], 'Einzelertrag (EUR)' : [],'underlying':[] }
        for index,row in self.pdReport.iterrows():      
            
            if row['Typ'] == "Optionen Cash Settlements":
                text = row['Beschreibung']
                symbol = text.split("(")[1].split(")")[0]  
                menge = 100
                code = ""
                if index+1 == self.pdReport.index.size:
                    nextsymbol = None
                else:
                    text = self.pdReport.at[index+1,'Beschreibung']
                    nextsymbol = text.split("(")[1].split(")")[0]  
            else:
                symbol = row['Symbol']
                menge = row['Menge']
                code = row['IB Code']
                if index+1 == self.pdReport.index.size:
                    nextsymbol = None
                else:
                    nextsymbol = self.pdReport.at[index+1,'Symbol']
                
            symitems = symbol.split()
            if len(symitems) == 4:
                ertrag = row['Gesamt Ertrag (EUR)']   
                ertragssumme += ertrag
                symbolertrag += ertrag
                underlying = symitems[0]
                optiondate = symitems[1]
                strikeprice = float(symitems[2])
                otype = symitems[3]  
                if code.find('C')>=0:
                    try:
                        tradeclosedate = datetime.strptime(row['Datum'], '%d.%m.%Y')
                    except:
                        continue
                if code.find('O')>=0:
                    dateo = row['Datum']
                    umenge += menge
                    if year == None:
                        year = int(row['Datum'][-4:])
                    try:
                        expirationdate = datetime.strptime(optiondate, '%d%b%y')
                        tradeopendate = datetime.strptime(dateo, '%d.%m.%Y')
                    except:
                        tradeopendate = None
                        daysleftopen = None
                        continue
                    daysleftopen = int((expirationdate - tradeopendate)/timedelta(days=1))
                    
            if nextsymbol != symbol:  
                if expirationdate != None and tradeclosedate != None and tradeopendate != None:
                    daysleftclose = int((expirationdate - tradeclosedate)/timedelta(days=1))
                    dayshold = int(daysleftopen-daysleftclose)
                    if dayshold == 0:
                        dayshold = 1
                else:
                    daysleftopen = None
                    daysleftclose = None
                    dayshold = None
                if "EURrate" in row and umenge!=0:
                    risikobetrag = strikeprice*abs(umenge)*100.0* row.EURrate * 0.2 
                    rendite = symbolertrag/risikobetrag * 100.0
                else:
                    risikobetrag = None
                    rendite = None

                if underlying != None:
                    dataList['Name'].append(symbol)
                    dataList['Risikobetrag'].append(risikobetrag)
                    dataList['Rendite %'].append(rendite)
                    if dayshold != None and rendite != None:
                        dataList['Rendite % p.a.'].append(rendite*365/dayshold)
                    else:
                        dataList['Rendite % p.a.'].append(None)
                    dataList['Open DTE'].append(daysleftopen)                            
                    dataList['Close DTE'].append(daysleftclose)
                    dataList['Ertrag (EUR)'].append(symbolertrag)
                    if umenge != 0:
                        dataList['Einzelertrag (EUR)'].append(symbolertrag/abs(umenge))
                    else:
                        dataList['Einzelertrag (EUR)'].append(None)
                    dataList['gehaltene Tage'].append(dayshold)
                    dataList['underlying'].append(underlying)
    
                tradeopendate = None
                tradeclosedate = None
                expirationdate = None
                symbolertrag = 0
                umenge = 0
                underlying = None
                
            
                                              
        if len(dataList['Name']) == 0:
            self.renditeList = pd.DataFrame()
        else:
            self.renditeList = pd.DataFrame(dataList)

        
 

class stockoptionReport(optionTypesReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'Aktien- und Indexoptionen'
        self.ertragStillhalter = 0


class futureoptionReport(optionTypesReport):
    def __init__(self):
        super().__init__()
        self.transactiontype = 'Optionen auf Futures'
        self.ertragStillhalter = 0

class optionCashSettlementReport(optionTypesReport):

    def __init__(self):
        optionTypesReport.__init__(self)
        self.transactiontype = 'Optionen Cash Settlements'

    def getHTML(self):
        (htmls,headline) = mainReport.getHTML(self)       
        headline = '<h4><strong>Optionen Barausgleich</strong></h4>'
        return (htmls,headline)

    def getSummaryText(self):
        return 'Optionen Barausgleich'

    def createDetailedReport(self):
        return mainReport.createDetailedReport(self)

    def prepareReport(self,year): 
        return       

    def recalcSum(self):
        mainReport.recalcSum(self)

    def getTransactions(self):
        return mainReport.getTransactions(self)

    def getTransactionsDetailed(self):
        return mainReport.getTransactionsDetailed(self)



class optionReport(termingeschaeftReport):
    def __init__(self):
        super().__init__()
        self.ertragsRelevant = True
        self.stockOptionReport = stockoptionReport()
        self.futureOptionReport = futureoptionReport()
        self.optionCashSettlementReport = optionCashSettlementReport()
        self.transactiontype = 'Optionen'

    def calcErtrag(self):
        self.rcsum = True
        if not self.stockOptionReport.pdReport.empty and not self.stockOptionReport.rcsum:
            self.stockOptionReport.recalcSum()
        if not self.futureOptionReport.pdReport.empty and not self.futureOptionReport.rcsum:
            self.futureOptionReport.recalcSum()
        self.ertragStillhalter = self.stockOptionReport.ertragStillhalter + self.futureOptionReport.ertragStillhalter        
        self.ertrag = None
        
        self.stockOptionReport.pdReport.infer_objects(copy=None)
        self.optionenverluste = 0
        if self.stockOptionReport.ertrag != None and not self.stockOptionReport.pdReport.empty:
            self.ertrag = self.stockOptionReport.ertrag               
            self.pdReport = self.stockOptionReport.pdReport
        self.futureOptionReport.pdReport.infer_objects(copy=None)
        if self.futureOptionReport.ertrag != None and not self.futureOptionReport.pdReport.empty:           
            if self.ertrag == None:
                self.ertrag = self.futureOptionReport.ertrag
                self.pdReport = self.futureOptionReport.pdReport
            else:
                self.ertrag += self.futureOptionReport.ertrag 
                self.pdReport['Stillhalter Startindex'] = self.pdReport['Stillhalter Startindex'].astype('object')
                self.pdReport = pd.concat([self.pdReport, self.futureOptionReport.pdReport.astype(self.pdReport.dtypes)], ignore_index=True)
        if self.optionCashSettlementReport.ertrag != None and not self.optionCashSettlementReport.pdReport.empty:
            self.optionCashSettlementReport.pdReport.infer_objects(copy=None)
            if self.optionCashSettlementReport.ertrag != None and not self.optionCashSettlementReport.pdReport.empty:
                if self.ertrag == None:
                    self.ertrag = self.optionCashSettlementReport.ertrag
                    self.pdReport = self.optionCashSettlementReport.pdReport
                else:
                    self.ertrag += self.optionCashSettlementReport.ertrag 
                    
                    
                    self.pdReport = pd.concat([self.pdReport, self.optionCashSettlementReport.pdReport], ignore_index=True)
        if self.ertrag != None and self.ertrag < 0:
            self.optionenverluste = self.ertrag
        
        
        if self.stockOptionReport.ertrag != None:
            self.ertragStockOption = self.stockOptionReport.ertrag - self.stockOptionReport.ertragStillhalter  
        else:
            self.ertragStockOption = None
        if self.futureOptionReport.ertrag != None:
            self.ertragFutureOption = self.futureOptionReport.ertrag - self.futureOptionReport.ertragStillhalter  
        else:
            self.ertragFutureOption = None
        self.ertragoptionCashSettlement = self.optionCashSettlementReport.ertrag    

    def prepareReport(self,year):
        self.stockOptionReport.prepareReport(year)
        self.futureOptionReport.prepareReport(year)
    
    def createReport(self,name):
        
        self.name = name
        self.stockOptionReport.createReport(self.stockOptionReport.transactiontype)
        self.futureOptionReport.createReport(self.futureOptionReport.transactiontype)
        self.optionCashSettlementReport.createReport(self.optionCashSettlementReport.transactiontype)
        self.calcErtrag()
    
    def _renditeDetailsPart2(self, rtype):
        
        
        
        
        symbols = sorted(set(self.renditeList['underlying']))
        dataList = {'Name' : [], 'Symbol' : [], 'Rendite %' : [], 'Rendite % p.a.': [], 'Open DTE' : [] ,'Close DTE' : [],'gehaltene Tage' : []}
        y = mainReport.year
        for u in symbols:   
            udata = self.renditeList[self.renditeList['underlying'] == u]
            
            
            risikobetrag = udata['Risikobetrag'].sum() if 'Risikobetrag' in udata else 0           
            oDTE = udata['Open DTE'].mean() if 'Open DTE' in udata else None
            cDTE = udata['Close DTE'].mean() if 'Close DTE' in udata else None
            dayshold = udata['gehaltene Tage'].mean() if 'gehaltene Tage' in udata else None
            ertrag = udata['Ertrag (EUR)'].sum()
            rendite = ertrag/risikobetrag * 100.0 if risikobetrag != 0 else 0      
            renditepa = rendite*365/dayshold if dayshold != None else None
            mainReport.data.statistic.setSymValue(rtype,u,'Anzahl',udata.index.size,y)    
            mainReport.data.statistic.setSymValue(rtype,u,'Ertrag (EUR)',ertrag,y)
            mainReport.data.statistic.setSymValue(rtype,u,'Einzelertrag (EUR)',ertrag/udata.index.size,y)
            mainReport.data.statistic.setSymValue(rtype,u,'Rendite %',rendite,y)
            mainReport.data.statistic.setSymValue(rtype,u,'Rendite % p.a.',renditepa,y)
            mainReport.data.statistic.setSymValue(rtype,u,'Open DTE',oDTE,y)
            mainReport.data.statistic.setSymValue(rtype,u,'Close DTE',cDTE,y)
            mainReport.data.statistic.setSymValue(rtype,u,'gehaltene Tage',dayshold,y)
            dataList['Name'].append(u)
            dataList['Symbol'].append(u)
            dataList['Rendite %'].append(rendite)
            dataList['Rendite % p.a.'].append(renditepa)
            dataList['Open DTE'].append(oDTE)
            dataList['Close DTE'].append(cDTE)
            dataList['gehaltene Tage'].append(dayshold)
        self.renditeList = pd.DataFrame(dataList).sort_values(by=['Rendite %'],ascending=False)
        symbols = list(self.renditeList['Symbol'])
        
        
        valueNames = ['Rendite %','Rendite % p.a.','Open DTE','Close DTE','gehaltene Tage']
        if mainReport.data.statistic.community:
            gdata = mainReport.data.statistic.getGlobalL1Data(rtype)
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
                if h in gdata:
                    dataList[h].append(gdata[h].mean())
                else:
                    dataList[h].append(np.nan)
                
        gm = pd.DataFrame(dataList)
        
        
        if mainReport.data.statistic.community:
            newList = pd.DataFrame()
            for s in symbols:
                dataList = {}
                udata = self.renditeList[self.renditeList['Symbol'] == s]
                if gdata.index.size > 0:
                    gudata = gdata[gdata['transaction'] == s]
                    if gudata.index.size > 0:
                        gudatasize = gudata['Anzahl']
                    else:
                        gudatasize = 0
                if udata.index.size > 1:
                    dataList['Name'] = [s, s + ' Community']
                    for h in valueNames:
                        if gudatasize >= 5:
                            gud = gudata[h].value
                        else:
                            gud = np.nan
                        dataList[h] = [udata[h].value, gud]
                    lm = pd.DataFrame(dataList)
                    newList = pd.concat([newList,udata,lm],ignore_index=True)
                else:
                    newList = pd.concat([newList,udata],ignore_index=True)
            self.renditeList = pd.concat([newList.dropna(axis=1, how='all'),gm],ignore_index=True)
        

        self.renditecoloring = []
        col = False 
        lastSymbol = None
        for i,r in self.renditeList.iterrows():
            if r['Symbol'] != lastSymbol:
                lastSymbol = r['Symbol']
                col = not col
            self.renditecoloring.append(col)
        dfs = self.renditeList.style.format(precision=2, decimal="," , subset=['Rendite %','Rendite % p.a.'], na_rep='')\
                .format(precision=0, decimal="" , subset=['Open DTE','Close DTE','gehaltene Tage'], na_rep='')\
                .hide()\
                .hide(subset=['Symbol'], axis=1)\
                .set_properties(**{'text-align': 'right'}, subset=valueNames)\
                .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])\
                .apply(self.formRendite, props='background-color:ghostwhite', axis=0)
        htmls = dfs.to_html().replace('<table ','<table class="table" ')
        htmllist = []
        htmllist.append([None,rtype+' Rendite-Details',htmls,''])  
        txt = '''
        <b>Rendite %</b> = GesamtertragEUR / BasispreisEUR * Menge<br>
        <b>Rendite % p.a.</b> = Rendite * 365 / gehalteneTage<br>
        <b>Open DTE</b> = Anzahl Tage bei Er&ouml;ffnung bis Termingesch&auml;ft endet.<br>
        <b>Close DTE</b> = Anzahl Tage beim Schliessen bis Termingesch&auml;ft endet.<br>
        '''
        htmllist.append([None,'',txt,''])
        return htmllist

    def renditeDetails(self):
        self.stockOptionReport._renditeDetails()        
        self.futureOptionReport._renditeDetails()
        self.optionCashSettlementReport._renditeDetails()

        dfs = [self.stockOptionReport.renditeList,self.futureOptionReport.renditeList,self.optionCashSettlementReport.renditeList]
        if any(not df.empty for df in dfs):
            self.renditeList = pd.concat([df.dropna(axis=1, how='all') for df in dfs if not df.empty], ignore_index=True)
            html = self._renditeDetailsPart2('Optionen')
            return html
        else:
            return None

    def getHTML(self,id=0):
        c = 0
        if id == 0:
            ret = list(self.stockOptionReport.getHTML())
            if len(self.futureOptionReport.pdReport.index) > 0:
                c = 2
            if len(self.optionCashSettlementReport.pdReport.index) > 0:
                c = 3
            if c>0:
                ret.append(c)
            return ret
        elif id == 1:
            return self.futureOptionReport.getHTML()
        elif id == 2:
            return self.optionCashSettlementReport.getHTML()

    def getTransactions(self):
        r = pd.DataFrame()
        t = self.stockOptionReport.getTransactions()    
        if not t.empty:
            r = t
        t = self.futureOptionReport.getTransactions()  
        if not t.empty:
            r = pd.concat([r,t],ignore_index=True)
        t = self.optionCashSettlementReport.getTransactions()  
        if not t.empty:
            r = pd.concat([r,t],ignore_index=True)
        return r

    def getTransactionsDetailed(self):
        r = pd.DataFrame()
        t = self.stockOptionReport.getTransactionsDetailed()    
        if not t.empty:
            r = t
        t = self.futureOptionReport.getTransactionsDetailed()  
        if not t.empty:
            r = pd.concat([r,t],ignore_index=True)
        t = self.optionCashSettlementReport.getTransactionsDetailed()  
        if not t.empty:
            r = pd.concat([r,t],ignore_index=True)
        return r
