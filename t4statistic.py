import report as rep
import pandas as pd
import numpy as np
import chart
import math
from datetime import date, timedelta



class t4statistic:
    
        supportedStatistik = ['Total','HC','Optionen','Aktien','CFDs','Futures'] 

        def __init__(self,data):
            self.data = data
            self.dflL1 = {} 
            self.dfgL1 = {} 
            self.gttwror = None
            self.pathdata = self.data.dataPath+'statistic_data_'
            self.save_fingerprints = False
            self.load()
            self.hcode = None
            self.activ = False
            self.mainReport = None
            self.year = None
            self.community = False
            self.changes = False
            
        def activate(self, activ):
            self.activ = activ

        def setCommunityCheck(self, check):
            self.community = check
            
        def load(self):
            
            for s in t4statistic.supportedStatistik:
                try:
                    self.dfgL1[s] = pd.read_csv(self.pathdata+s+'.csv')                    
                except:
                    self.dfgL1[s] = pd.DataFrame()
                self.dflL1[s] = pd.DataFrame()
            

        def sethcode(self,hcode,year):
            if not self.save_fingerprints:
                return
            
            self.hcode = hcode + year * 10000000
            c = self.dfgL1['HC'].columns
            if 'hcode' in c:
                dfy = self.dfgL1['HC'][(self.dfgL1['HC']['year'] == year) & (self.dfgL1['HC']['hcode'] == self.hcode)]
                if not dfy.empty:
                    return False
            self.changes = True
            data = {}
            data['year'] = [int(year)]
            data['hcode'] = [self.hcode]
            data['tw'] = [0.0]
            data['data'] = [""]
            df = pd.DataFrame(data)
            self.dfgL1['HC'] = pd.concat([self.dfgL1['HC'],df],ignore_index=True)

        def save(self):
            if not self.save_fingerprints or self.hcode is None or self.year is None:
                return
            
            dfy = self.dfgL1['HC'][(self.dfgL1['HC']['year'] == self.year) & (self.dfgL1['HC']['hcode'] == self.hcode)]
            dfHCindex = dfy['data'].index[0]
            d = dfy['data'].iloc[0]
            if str(d) == 'nan':
                datalist = []
            else:
                datalist = d.split()
            newData = []
            for s in t4statistic.supportedStatistik:
                if not self.dflL1[s].empty and s not in datalist:
                    newData.append(s)
            if len(newData) > 0:
                datalist += newData
                delimiter = " " 
                self.dfgL1['HC'].at[dfHCindex,'data'] = delimiter.join(datalist)
                if not self.changes:
                    print('sys: new single statistic data', newData)
                    self.saveSingleStatistic('HC')
                    self.saveSingleStatistic('Total')
                    for s in newData:
                        self.saveSingleStatistic(s)
            if not self.changes:
                return
            print('sys: new statistic data')
            for s in t4statistic.supportedStatistik:
                self.saveSingleStatistic(s)

        def newData(self, st):
            
            dfy = self.dfgL1['HC'][(self.dfgL1['HC']['year'] == self.year) & (self.dfgL1['HC']['hcode'] == self.hcode)]
            datalist = dfy['data'].iloc[0]
            if str(datalist) == 'nan':
                return True
            return datalist.find(st) < 0

        def saveSingleStatistic(self,st):
            
            if self.save_fingerprints and self.dfgL1[st].index.size > 0:
                self.dfgL1[st].to_csv(self.pathdata+st+'.csv', index=False)

        def set(self,stype,transaction,sym,value,year):
            
            if year != self.year:
                if self.year == None:
                    self.year = int(year)
                else:
                    return
            data = {}
            data['transaction'] = [transaction]
            data['symbol'] = [sym]
            data['value'] = [value]
            df = pd.DataFrame(data).dropna(axis=1, how='all')
            self.dflL1[stype] = pd.concat([self.dflL1[stype],df],ignore_index=True)

        def isKnown(self,sym,stype,year):
            return not self.changes

        def setTotalErtrag(self,sym,ertrag,year):
            if not self.activ:
                return
            
            self.setSymValue('Total',sym,'Ertrag',ertrag,year)

        def setSymValue(self,stype,transaction,sym,value,year):
            if not self.activ:
                return
            
            self.set(stype,transaction,sym,value,year)     

        def getGlobalL1Data(self,type):
            df = self.dfgL1[type]
            if 'year' not in df.columns:
                return df
            return df[df['year'] == self.year]

        def setStatistik(self,mainReport,statistic):
            self.community = statistic == 'community'
            self.save_fingerprints = False
            self.hcode = None
            self.changes = False
            year = mainReport.year
            self.mainReport = mainReport
            if year != self.year:
                raise ValueError('syserr: todo')
            if not self.activ:
                return
            if self.community:
                
                
                self.save_fingerprints = True
                hcode = self.data.ibb[mainReport.aktivesKonto][year].get('hcode')
                if hcode is not None:
                    self.sethcode(hcode,year)
            print('sys: creating statistics')
            htmlpostlist = []
            self.resgL2 = pd.DataFrame() 
            self.reslL2 = pd.DataFrame() 
            self.resgL3 = pd.DataFrame() 
            self.reslL3 = pd.DataFrame() 
            dataListsum = ['Anzahl' ]
            dataListmean = ['Rendite %', 'Einzelertrag (EUR)', 'Ertrag (EUR)' ]
            
            year = str(year)
            iyear = int(year)
            lyear = str(iyear-1)
            startDatum = self.mainReport.data.yearinfo[iyear]['startdt']
            month = int((self.mainReport.data.yearinfo[iyear]['enddt'] - startDatum)/timedelta(days=30))+1
            gmonth = 0
            gtransaction = pd.DataFrame()
            
            for st in self.mainReport.reports:
                tr = self.mainReport.reports[st].getTransactions().copy()
                if not tr.empty:
                    tr['type'] = st
                    tr['Datum'] = pd.to_datetime(tr['Datum'], errors='coerce', dayfirst=True).dt.date
                    gtransaction = pd.concat([gtransaction,tr],ignore_index=True)
            for st in t4statistic.supportedStatistik:
                
                if st == 'HC':
                    continue
                if st != 'Total':
                    
                    if st in self.mainReport.reports:
                        html = self.mainReport.reports[st].renditeDetails()
                        if  html != None:
                            htmlpostlist += html
                    else:
                        continue
                
                dfst = self.dflL1[st]
                if not dfst.empty:
                    
                    
                    
                    symbols = list(set(dfst['symbol']))
                    transactions = list(set(dfst['transaction']))       
                    result = {'transaction':[], 'year':[]}   
                    for s in symbols:
                        result[s] = []
                    for t in transactions:
                        result['transaction'].append(t)
                        result['year'].append(iyear)
                        for s in symbols:
                            dfstselect = dfst[(dfst['transaction'] == t) & (dfst['symbol'] == s)]
                            value = dfstselect['value'].iloc[0]
                            result[s].append(value)
                    df = pd.DataFrame(result)
                    
                    if self.hcode is not None and ((self.changes and not df.empty) or self.newData(st)):
                        print('sys: new global statistic data',st)
                        if self.dfgL1[st].index.size > df.index.size and st != 'Total':
                            
                            dfg = self.dfgL1[st].sort_values(by=['Ertrag (EUR)'],ascending=False)
                            deli = []
                            for index,row in df.iterrows():
                                dfs = dfg[(dfg['Ertrag (EUR)'] == row['Ertrag (EUR)']) & (dfg['Rendite %'] == row['Rendite %'])\
                                & (dfg['year'] == row['year']) & (dfg['transaction'] == row['transaction'])]
                                if dfs.index.size > 0:
                                    deli.append(index)                            
                            if len(deli) > 0:
                                
                                dfc = df.drop(deli)   
                                
                            else:
                                dfc = df
                            if len(deli)/df.index.size > 0.3:
                                
                                
                                
                                deli = []
                                for index,row in dfc.iterrows():
                                    lastdelta = 1000000000
                                    lastindex = None
                                    for indexg,rowg in dfg.iterrows():
                                        if rowg['year'] != row['year'] or rowg['transaction'] != row['transaction']:
                                            continue
                                        delta = abs(row['Ertrag (EUR)'] - rowg['Ertrag (EUR)']) 
                                        if delta > lastdelta:
                                            break
                                        if indexg not in deli:
                                            lastdelta = delta
                                            lastindex = indexg
                                    if lastindex != None:
                                        deli.append(lastindex)   
                                self.dfgL1[st].drop(deli, inplace=True)        
                        else:
                            dfc = df
                        
                        self.dfgL1[st] = pd.concat([self.dfgL1[st],dfc],ignore_index=True)
                    
                    if 'Rendite %' in df.columns:
                        
                        dft = df
                        dft['type'] = st
                        self.reslL2 = pd.concat([self.reslL2,dft[['type','transaction','Ertrag (EUR)','Einzelertrag (EUR)','Rendite %','Anzahl']]],ignore_index=True)
                        dft = self.reslL2
                        
                        dftst = dft[dft['type'] == st]
                        result = {'type': [st]}
                        anzahlsum = dftst['Anzahl'].sum()
                        
                        for d in dataListsum:
                            result[d] = [dftst[d].sum()]
                        
                        for d in dataListmean:
                            w = dftst[d] * dftst['Anzahl']
                            value = w.sum()/anzahlsum
                            result[d] = [value]
                        df = pd.DataFrame(result)
                        
                        self.reslL3 = pd.concat([self.reslL3,df],ignore_index=True)
                        if self.reslL3.index.size == 0:
                            return
                        L3anzl = self.reslL3['Anzahl'].sum()
                        if L3anzl == 0:
                            return
                        l2sum = self.reslL2['Anzahl'].sum()
                        self.reslL2['used%'] = self.reslL2['Anzahl']/l2sum*100.0
                        self.reslL3['used%'] = self.reslL3['Anzahl']/L3anzl*100.0
                        self.WinPerTransaction_l = round(self.reslL3['Ertrag (EUR)'].sum()/L3anzl,2)
                        self.TransactionPerMonth_l = round(L3anzl/month,1)
                    
                    
                
                
                
                if 'Rendite %' in self.dfgL1[st].columns:    
                    
                    dft = self.getGlobalL1Data(st)
                    current_date = date.today()
                    if int(current_date.strftime("%Y")) == iyear:
                        gmonth = int(current_date.strftime("%m"))
                    else:
                        gmonth = 12
                    
                    self.year -= 1
                    dftlyear = self.getGlobalL1Data(st)
                    self.year += 1
                    if not dftlyear.empty:
                        dft = pd.concat([dft,dftlyear],ignore_index=True)
                        gmonth += 12
                    if not dft.empty:
                        
                        dft = dft.copy()
                        
                        dft['type'] = st
                        transactions = list(set(dft['transaction']))  
                        result = {'type':[],'transaction':[],'Ertrag (EUR)':[],'Einzelertrag (EUR)':[],'Rendite %':[],'Anzahl':[]}
                        dataListsum = {'Anzahl'}
                        dataListmean = {'Rendite %', 'Einzelertrag (EUR)', 'Ertrag (EUR)' }
                        for t in transactions:
                            result['type'].append(st)
                            result['transaction'].append(t)
                            dfttr = dft[dft['transaction'] == t]
                            for d in dataListsum:
                                result[d].append(dfttr[d].sum()/gmonth*12)
                            anzsum = dfttr['Anzahl'].sum()
                            for d in dataListmean:
                                w = dfttr[d] * dfttr['Anzahl']
                                if anzsum != 0:
                                    result[d].append(w.sum()/anzsum)
                                else:
                                    result[d].append(0)
                        df = pd.DataFrame(result)
                        self.resgL2 = pd.concat([self.resgL2,df],ignore_index=True)
                        dft = self.resgL2
                        
                        dftst = dft[dft['type'] == st]
                        result = {'type': [st]}
                        for d in dataListsum:
                            result[d] = [dftst[d].sum()]
                        anzsum = dftst['Anzahl'].sum()
                        for d in dataListmean:
                            w = dftst[d] * dftst['Anzahl']
                            result[d] = [w.sum()/anzsum]
                        df = pd.DataFrame(result)
                        self.resgL3 = pd.concat([self.resgL3,df],ignore_index=True)

            L3anzg = self.resgL3['Anzahl'].sum() if not self.resgL3.empty else 0
            show_community = self.community and L3anzg > 0
            self.TransactionPerMonth_g = None
            self.resgOptionenTopUsed = pd.DataFrame()
            if L3anzg > 0:
                sumgL2 = self.resgL2['Anzahl'].sum()
                self.resgL2['used%'] = self.resgL2['Anzahl']/sumgL2*100.0
                self.resgL3['used%'] = self.resgL3['Anzahl']/L3anzg*100.0
                self.WinPerTransaction_g = round(self.resgL3['Ertrag (EUR)'].sum()/L3anzg,2)
                if not self.dfgL1['HC'].empty:
                    self.TransactionPerMonth_g = round(L3anzg/gmonth/self.dfgL1['HC'].index.size,1)
                self.resgOptionenTopUsed = self.resgL2[self.resgL2['type'] == 'Optionen'].sort_values(by='used%',ascending=False)
            
            
            
            
            
            
            
            
            
            
            

            if self.reslL2.empty:
                return
                
            
            rankttwror = -1
            self.gttwror = None
            if gtransaction.index.size > 0:
                gtransaction = gtransaction.sort_values(by=['Datum'])
                maxcf = max(gtransaction['E/A (EUR)'].max(),25000)
                gttwror = TTWROR(maxcf)
                gttwror.transaction(startDatum,'Start',0,maxcf)
                for index,row in gtransaction.iterrows():
                    
                    gttwror.transaction(row['Datum'],row['type'],row['Gesamt Ertrag (EUR)'],row['E/A (EUR)'])
                self.lttwror =  gttwror.cTTWROR()
                self.pdttwror = pd.DataFrame(gttwror.values)
                self.pdttwror = self.pdttwror[self.pdttwror['Datum'] >= startDatum]
                
                totals = self.dfgL1['Total']
                if {'transaction', 'Ertrag'}.issubset(totals.columns):
                    community_returns = totals.loc[totals['transaction'] == 'TTWROR', 'Ertrag'].dropna()
                    if not community_returns.empty:
                        self.gttwror = round(community_returns.median(),1)
                        higherttwror = (community_returns > self.lttwror).sum()
                        lowerttwror = (community_returns < self.lttwror).sum()
                        if higherttwror + lowerttwror > 0:
                            rankttwror = int(higherttwror / (higherttwror + lowerttwror) / 0.05) * 5
                if self.hcode is not None:
                    fingerprints = self.dfgL1['HC']
                    matching = fingerprints.index[fingerprints['hcode'] == self.hcode]
                    if len(matching) == 1 and fingerprints.at[matching[0], 'tw'] != int(self.lttwror):
                        fingerprints.at[matching[0], 'tw'] = int(self.lttwror)
                        print('sys: new twor')
                        self.saveSingleStatistic('HC')
                self.mainReport.ttwror = self.lttwror
                fdate = gtransaction['Datum'].iloc[0]
                ldate = gtransaction['Datum'].iloc[-1]
                days = int((ldate - fdate)/timedelta(days=1))
                if self.lttwror > 1000:
                    raise ValueError('syserr: todo')
                    
                if rankttwror >= 0:
                    print('sys: rank top',round(rankttwror,2)+5,'ttwror',self.lttwror,'days',days)
                else:
                    print('sys: ttwror',self.lttwror,'days',days)
                if self.hcode is not None and gtransaction.index.size > 10 and self.changes and days > 270: 
                    newRow = { 'transaction' : ['TTWROR'], 'year' : [iyear], 'Ertrag' : [self.lttwror] }
                    df = pd.DataFrame(newRow)
                    self.dfgL1['Total'] = pd.concat([self.dfgL1['Total'],df],ignore_index=True)
            else:
                return

            self.reslOptionenTopUsed = self.reslL2[self.reslL2['type'] == 'Optionen'].sort_values(by=['used%'],ascending=False)
            show_community_options = show_community and not self.resgOptionenTopUsed.empty
            

            
            self.htmllist = []
            
            htmleft = chart.setDoughnut(self.reslL3,'type','used%','Deine Transaktionen','%','PA1A',400,['#00549f','#407fb7','#8ebae5','#c7ddf2','#e8f1fa'])
            htmright = chart.setDoughnut(self.resgL3,'type','used%','Community Transaktionen','%','PA1B',250,['#4d5665','#68707c','#828998','#959ca7','#acb0b8']) if show_community else ''
            htmleft = "<p>Deine Transaktionen</p>" + htmleft
            htmright = "<p>Community Transaktionen</p>" + htmright if show_community else ''
            self.htmllist.append([None,'Transaktions Aufteilung',htmleft,htmright])
            self.htmllist.append(["&#10162;",'Mittlerer Ertrag per Transaktion',chart.setValue(self.WinPerTransaction_l,"EUR",'PA2A',100,40,'#00549f'),\
                             chart.setValue(self.WinPerTransaction_g,"EUR",'PA2B',100,32,'#4d5665') if show_community else ''])
            self.htmllist.append(["&#10162;",'Mittlere Anzahl Transaktion pro Monat',chart.setValue(self.TransactionPerMonth_l,"",'PA4A',100,40,'#00549f'),\
                             chart.setValue(self.TransactionPerMonth_g,"",'PA4B',100,32,'#4d5665') if show_community and self.TransactionPerMonth_g is not None else ''])
            headline = 'True Time Weighted Rate Of Return'
            if rankttwror >= 0 and rankttwror < 50 and self.community:
                headline += '<br>Deine Position in der Community: '
                if rankttwror < 20:
                    headline += '<b>Top '+str(rankttwror+5)+' %</b>'
                else:
                    headline += 'Top '+str(rankttwror+5)+' %'
                    
            self.htmllist.append(["&#10162;",headline,chart.setValue(self.lttwror,"%",'PA3A',100,40,'#00549f'),\
                             chart.setValue(self.gttwror,"%",'PA3B',100,32,'#4d5665') if self.community and self.gttwror is not None else ''])
            self.htmllist.append([None,"",chart.setTTWRORLineChart(self.pdttwror,'PA10A',700),''])
            if show_community:
                self.htmllist.append([None,'Mittlere Ertrag pro abgeschlossener Transaktion<br>(Open + Close)', \
                            chart.setMultiBarChart('type', self.resgL3,self.reslL3,\
                                                    'Ertrag (EUR)', 'Ertrag (EUR)', 'Community Ertrag', 'Dein Ertrag','EUR p.T.','#4d5665','#00549f','PA5A',600),''])
                
                (s,e) = rep.mainReport.data.startenddt()
                duration = (e-s)/timedelta(days=30)
                if self.reslL3.index.size > 1:
                    html = chart.setLineChart(self.resgL3,self.reslL3,'type','Ertrag (EUR)',\
                            'Ertrag (EUR)','Ertrag (EUR)','EUR p.M.','PA6A',600,'#4d5665','#00549f',min(100,L3anzg/2),gmonth,duration)
                    if len(html)>0:
                        self.htmllist.append([None,'Mittlerer Monatsertrag',html,''])
            txt = ''    
            if self.reslOptionenTopUsed.index.size > 0:
                self.htmllist.append([None,'H&auml;ufig gehandelte Optionen',chart.setMultiChart(self.reslOptionenTopUsed,'used%','Rendite %',"Dein Anteil","Deine Rendite","%","%",'PA7A',400,'#00549f'),\
                                 chart.setMultiChart(self.resgOptionenTopUsed,'used%','Rendite %',"Anteil","Rendite","%","%",'PA7B',400,'#4d5665') if show_community_options else ''])
                
                
                df = self.reslOptionenTopUsed                
                
                mask = (df['Ertrag (EUR)'] != 0)                
                
                df['sucrate'] = 0.0                
                
                df.loc[mask, 'sucrate'] = (
                    df.loc[mask, 'used%'] ** 2 *
                    np.log2(np.abs(df.loc[mask, 'Ertrag (EUR)'])) *
                    np.sign(df.loc[mask, 'Ertrag (EUR)'])
                )                
                self.reslOptionenTopUsed = df
                if show_community_options:
                    df = self.resgOptionenTopUsed
                    mask = df['Ertrag (EUR)'] != 0
                    df['sucrate'] = 0.0
                    df.loc[mask, 'sucrate'] = (
                        df.loc[mask, 'used%'] ** 2 *
                        np.log2(np.abs(df.loc[mask, 'Ertrag (EUR)'])) *
                        np.sign(df.loc[mask, 'Ertrag (EUR)'])
                    )
                
                if self.reslOptionenTopUsed.index.size > 10:
                    
                    self.htmllist.append([None,'Optionen mit positivem Ergebnis-Beitrag',\
                                     chart.setMultiChart(self.reslOptionenTopUsed.sort_values(by=['sucrate'],ascending=False),\
                                                         'used%','Rendite %',"Dein Anteil","Deine Rendite","%","%",'PA8A',400,'#00549f'),\
                                     chart.setMultiChart(self.resgOptionenTopUsed.sort_values(by=['sucrate'],ascending=False),\
                                                         'used%','Rendite %',"Anteil","Rendite","%","%",'PA8B',400,'#4d5665') if show_community_options else ''])
                    self.htmllist.append([None,'Optionen mit geringem oder negativem Ergebnis-Beitrag',\
                                     chart.setMultiChart(self.reslOptionenTopUsed[self.reslOptionenTopUsed['Rendite %'] < 1.0].sort_values(by=['sucrate']),\
                                                         'used%','Rendite %',"Dein Anteil","Deine Rendite","%","%",'PA9A',400,'#00549f'),\
                                     chart.setMultiChart(self.resgOptionenTopUsed[self.resgOptionenTopUsed['Rendite %'] < 1.0].sort_values(by=['sucrate']),\
                                                         'used%','Rendite %',"Anteil","Rendite","%","%",'PA9B',400,'#4d5665') if show_community_options else ''])
                
                txt += 'Balkengrafik zeigt %-Anteil Transaktionen zum Wertpapier in Bezug zur Gesamtanzahl Transaktionen (Skala links).<br>Liniengrafik zeigt die mittl. Wertpapier Rendite (Skala rechts).<br>'
            if not self.community:
                txt += '<br><br><b>Wenn du bei der Datenbereitstellung zum Statistik Report den "Community Vergleich" aktivierst, erh&auml;ltst du noch weitere Auswertungen.</b><br>Zu jeder deiner Performance Infos siehst du dann den Vergleichswert der Community und kannst im Vergleich daraus Ideen f&uuml;r deine Handelsstrategie ableiten. Ausserdem werden noch weitere Auswertungen in diesem Report erg&auml;nzt.'
            else:
                txt += "<b>Eigene Werte</b> sind blau dargestellt.<br>"
                txt += "<b>Community Werte</b> sind schwarz oder grau dargestellt."
            self.htmllist.append([None,'',txt,''])
            self.htmllist += htmlpostlist
            
            if 'Cash-Bericht' in self.mainReport.reports and not self.mainReport.reports['Cash-Bericht'].prepared and len(self.mainReport.waehrungen) > 1 :
                txt = '<p>Um die Ertrags&uuml;bersichten mit Fremdw&auml;hrungsreporting noch besser bestimmen zu k&ouml;nnen, solltest du den Cash-Bericht im IB-Broker CSV Kontoauszug mit ausleiten. Weitere Details hierzu findest du in den <a href="https://t4ri.de/optionen/erstellung-der-finanzuebersicht/faq/" target="_blank"><b>FAQ</b></a>.</p>'
                self.htmllist.append([None,'Hinweis',txt,''])
            
            anz = int(gtransaction.index.size)
            maxkosten = 1.0
            txt = "<p>F&uuml;r die Erstellung einer Ertrags&uuml;bersichten mit Fremdw&auml;hrungsreporting werden auf vielen Plattformen neben einer Grundpauschale Kosten zwischen 0.10 EUR und " + "{:.2f}".format(maxkosten) + " EUR pro Buchungsvorgang erhoben.<br><br>"
            kosten = round(anz*maxkosten,2)
            if kosten < 50.0:
                kosten = 50.0
            txt += "Unser Service ist kostenlos: <b>Du hast somit Kosten von ca. " + str(int(kosten)) + ".- EUR eingespart.</b><br><br>" 
            if kosten >= 50.0:
                txt += "Bitte helfe uns, dass der Kostenbeitrag zur Erstellung der Finanz&uuml;bersicht f&uuml;r dich freiwillig bleiben kann. "
                txt += "Wenn du einen Teil deiner Einsparung f&uuml;r die Weiterentwicklung von t4ri.de spenden m&ouml;chtest, w&uuml;rdest du dir, uns und allen Nutzern helfen, dass der Dienst weiterhin kostenfrei bereit gestellt werden kann.<br>"
                txt += '<br>Link zum <a href="https://www.paypal.com/donate/?hosted_button_id=WFS84VXPJBPYU" target="_blank"><b>t4ri Spendenkonto</b></a>.</p>'  

            self.htmllist.append([None,'Kosten-Einsparung',txt,''])
        
            rep.mainReport.data.writeHTML_StatReport('StatistikReport',self.htmllist)

class TTWROR:
    
        def __init__(self,minKap=25000.0):
            
            self.value = 0.0
            self.r1 = 1.0
            self.cttwror1 = self.r1
            self.count = 0
            self.values = { 'Datum':[], 'ttwror':[], 'type':[] }
            self.Mindestkapital = minKap



        
        
        
        
        
        
        
        

        def transaction(self,datum,ttype,ea,cf):
            
            
            

            if math.isnan(cf):
                cf = 0
            MVB = self.value
            MVE = MVB + ea + cf
            if MVE < self.Mindestkapital:
                
                ns = self.Mindestkapital - MVE
                
                cf += ns
                MVE = self.Mindestkapital
            outv = abs(cf) if cf < 0 else 0
            MVEout = MVE + outv
            inv = cf if cf > 0 else 0
            MVBin = MVB + inv
            self.value = MVE
            
            if MVBin != 0.0:
                
                self.r1 = MVEout/MVBin
            else:
                self.r1 = 1.0
            self.cttwror1 = self.cttwror1 * self.r1 
            self.values['Datum'].append(datum)
            self.values['ttwror'].append(self.cTTWROR())
            self.values['type'].append(ttype)
            self.count += 1
            
            

    
        def cTTWROR(self):
            




   
            return round((self.cttwror1-1)*100.0,2)

        def aTTWROR(self):
            




   
            if self.count == 0:
                return 0.0
            return round((self.cttwror1**(1/float(self.count))-1)*100.0,2)
            
