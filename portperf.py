import report as rep
import pandas as pd
import numpy as np
import html
import re
from datetime import date, datetime, timedelta

uml_dict = {
    'ä': '&auml;',  
    'ö': '&ouml;',  
    'ü': '&uuml;',  
    'Ä': '&Auml;',  
    'Ö': '&Ouml;',  
    'Ü': '&Uuml;', 
    'ß': '&szlig;',
    '€': '&euro;'
     }
ruml_dict = {
    '&auml;':'ä',  
    '&ouml;':'ö',  
    '&uuml;':'ü',  
    '&Auml;':'Ä',  
    '&Ouml;':'Ö',  
    '&Uuml;':'Ü', 
    '&szlig;':'ß',
    '&euro;':'€'
     }


def calculate_pp_gross(wert, gross_currency, booking_currency, datum, rate_getter):
    
    if not gross_currency or gross_currency == booking_currency:
        return booking_currency, 1.0, wert

    gross_eur_rate = 1.0 if gross_currency == 'EUR' else rate_getter(gross_currency, datum)
    booking_eur_rate = 1.0 if booking_currency == 'EUR' else rate_getter(booking_currency, datum)
    if pd.isna(gross_eur_rate) or pd.isna(booking_eur_rate) \
            or gross_eur_rate <= 0.0 or booking_eur_rate <= 0.0:
        raise ValueError('cuserr: Ungueltiger Wechselkurs fuer Portfolio Performance.')

    exchange_rate = gross_eur_rate / booking_eur_rate
    return gross_currency, exchange_rate, round(wert / exchange_rate, 2)

class ppsymbol():
    slist = {}

    
    def __init__(self,name,symbol,wkn,isin,waehrung=''):
        self.name = None
        self.symbol = None
        self.wkn = None
        self.isin = None
        self.waehrung = None
        if name.find('DL') > 0:
            name = name[:name.find('DL')-1]
        if symbol in ppsymbol.slist:
            s = ppsymbol.slist[symbol]
            self.symbol = symbol
            if len(s.name) > 0:
                self.name = s.name
            else:
                self.name = name
            if len(s.wkn) > 0:
                self.wkn = s.wkn
            else:
                self.wkn = wkn
            if len(s.isin) > 0:
                self.isin = s.isin
            else:
                self.isin = isin
            if len(s.waehrung) > 0:
                self.waehrung = s.waehrung
            else:
                self.waehrung = waehrung
            ppsymbol.slist[symbol] = self
            del s
        else: 
            self.name = name
            self.symbol = symbol
            self.wkn = wkn
            self.isin = isin
            self.waehrung = waehrung
            ppsymbol.slist[symbol] = self

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name},{self.symbol},{self.wkn},{self.isin},{self.waehrung})"

class ppReport():

    def __init__(self,reports):
        super().__init__()
        self.r = reports
        self.ppimport = []
        
    def escape(self,text):
        t = html.escape(text)
        for k in uml_dict.keys():
            t = t.replace(k, uml_dict[k])
        return t
        
    def setppLink(self,f,symbol,index,id):
        
        if rep.mainReport.data.ppKonto[f].loc[index]['link'] != None:
            
            raise ValueError('syserr: todo')
        rep.mainReport.data.ppKonto[f].at[index,'link'] = id
        if len(rep.mainReport.data.ppKonto[f].loc[index]['Notiz']) == 0:
            rep.mainReport.data.ppKonto[f].at[index,'Notiz'] = symbol

    def setppLinkGetRef(self,f,symbol,index,id,vdelta,tdelta):
        
        self.setppLink(f,symbol,index,id)
        ref = rep.mainReport.data.ppKonto[f].loc[index]['ref']
        return (f,ref,vdelta,tdelta)
        
    def findppTrade(self,symbol,datum,betrag,waehrung,typ,deltav):
        dbg_symbol = '__nodbg__'
        
        dbg = symbol.find(dbg_symbol) >= 0
        if dbg:
            print('findpp',datum,symbol,betrag,waehrung,typ,deltav)
        candidates = []
        matching_accounts = []
        for account_order, f in enumerate(rep.mainReport.data.ppKonto):
            tdelta_min = 1000
            vdelta_min = 1000
            tindex_min = None
            vindex_min = None
            if rep.mainReport.data.ppKonto[f].size > 0 and rep.mainReport.data.ppKonto[f].iloc[0]['Buchungswaehrung'] == waehrung:
                matching_accounts.append(f)
                for index, row in rep.mainReport.data.ppKonto[f].iterrows():
                    if row['Typ'] == typ:
                        if pd.notna(row['link']) and row['link'] != '':
                            continue
                        tdelta = abs(int((row['Datum'] - datum) / timedelta(days=1)))
                        vdelta = abs(float(row['Wert']) - betrag)
                        if dbg:
                            print(f,index,row['Datum'],row['Wert'],row['link'],tdelta,vdelta)
                        if tdelta == 0 and vdelta == 0:
                            tdelta_min = tdelta
                            vdelta_min = vdelta
                            tindex_min = index
                            vindex_min = index
                            break
                        else:
                            if tdelta < tdelta_min:
                                tdelta_min = tdelta
                                tindex_min = index
                            if vdelta < vdelta_min:
                                vdelta_min = vdelta
                                vindex_min = index
                if dbg:
                    print(datum,symbol,betrag,waehrung,typ,deltav,tindex_min,tdelta_min,vindex_min,vdelta_min)
                
                
                if tindex_min == None or vindex_min == None:
                    continue
                if tdelta_min == 0 and vdelta_min == 0 and tindex_min == vindex_min:
                    candidates.append(((0, 0, 0, account_order), f, tindex_min, vdelta_min, tdelta_min))
                    continue
                if tdelta_min == 0 and vdelta_min <= deltav and tindex_min == vindex_min:
                    candidates.append(((1, tdelta_min, vdelta_min, account_order), f, tindex_min, vdelta_min, tdelta_min))
                    continue
                if tdelta_min < 5 and vdelta_min <= deltav and abs(tindex_min - vindex_min)<10:
                    candidate_tdelta = abs((datum - rep.mainReport.data.ppKonto[f].loc[vindex_min]['Datum']) / timedelta(days=1))
                    candidates.append(((2, candidate_tdelta, vdelta_min, account_order), f, vindex_min, vdelta_min, candidate_tdelta))
                    continue
                candidate_tdelta = abs((datum - rep.mainReport.data.ppKonto[f].loc[vindex_min]['Datum']) / timedelta(days=1))
                if candidate_tdelta < 10 and vdelta_min <= deltav:
                    candidates.append(((3, candidate_tdelta, vdelta_min, account_order), f, vindex_min, vdelta_min, candidate_tdelta))
        if candidates:
            _, f, index, vdelta_min, tdelta_min = min(candidates, key=lambda item: item[0])
            if dbg:
                print('selected', f, index, vdelta_min, tdelta_min)
            return self.setppLinkGetRef(f,symbol,index,1,vdelta_min,tdelta_min)
        if dbg:
            print('no fit')
        return (matching_accounts[0] if matching_accounts else None,None,None,None)

    def ppImportSecurities(self,name):
        if self.r[name].ertrag == None:
            return
        df = self.r[name].pdReport
        for index, row in df.iterrows():
            datum = pd.to_datetime(row['Datum'], dayfirst=True).date()
            if datum.year == rep.mainReport.year:
                
                
                betrag =  float(row['E/A'])
                waehrung = row['W&auml;hrung']
                
                symbol = ''
                notiz = ''
                if row['Kenn.'][:2] == 'AK':
                    typ = 'Kauf'
                    symbol = row['Symbol']
                elif row['Kenn.'][:2] == 'AV': 
                    typ = 'Verkauf'
                    symbol = row['Symbol']
                elif row['Kenn.'][:2] == 'GS': 
                    typ = 'Kauf'
                    symbol = row['Symbol']
                elif row['Kenn.'][:2] == 'LV': 
                    typ = 'Verkauf'
                    symbol = row['Symbol']
                elif row['Kenn.'][:2] == 'WK':
                    typ = 'Kauf'
                    notiz = row['Symbol']
                elif row['Kenn.'][:2] == 'WV': 
                    typ = 'Verkauf'
                    notiz = row['Symbol']
                elif row['Kenn.'][:2] == 'WA': 
                    typ = 'Verkauf'
                    notiz = f"{row['Symbol']} Abschreibung"
                elif row['Kenn.'][:2] == 'Sp': 
                    continue 
                else:
                    raise ValueError('syserr: todo '+row['Kenn.'])
                prov = float(row['Prov.'])
                (name,ref,vdelta,tdelta) = self.findppTrade(row['Symbol'],datum,betrag,waehrung,typ,5.0)
                if ref != None:
                    if vdelta != 0 and vdelta != abs(prov):
                        
                        self.ppimport.append((name,'vdelta',row['Datum'],betrag,waehrung,typ,symbol,notiz,ref,''))
                    if tdelta != 0:
                        self.ppimport.append((name,'tdelta',row['Datum'],betrag,waehrung,typ,symbol,notiz,ref,''))
                    if vdelta != abs(prov):
                        if prov!=0:
                            self.ppimport.append((name,'prov',row['Datum'],prov,waehrung,'Gebuehren',symbol,notiz,None,''))
                    continue
                
                betrag +=  prov
                (name,ref,vdelta,tdelta) = self.findppTrade(row['Symbol'],datum,betrag,waehrung,typ,0.01*abs(betrag))
                if ref != None:
                    if vdelta != 0:
                        self.ppimport.append((name,'vdelta',row['Datum'],betrag,waehrung,typ,symbol,notiz,ref,''))
                    if tdelta != 0:
                        self.ppimport.append((name,'tdelta',row['Datum'],betrag,waehrung,typ,symbol,notiz,ref,''))
                    continue
                
                self.ppimport.append((name,'ertrag',row['Datum'],betrag-prov,waehrung,typ,symbol,notiz,None,abs(row['Menge'])))
                if prov!=0:
                    self.ppimport.append((name,'prov',row['Datum'],prov,waehrung,'Gebuehren',symbol,notiz,None,''))

    def ppImportOptionen(self, name):
        if self.r[name].ertrag == None:
            return
        df = self.r[name].pdReport
        lastdatum = None
        lastsymbol = None
        if self.optionsErtrag=='zins':
            
            new_items = []
            lastdatum = None
            lastsymbol = None
            leg = None
            for index, row in df.iterrows():
                datum = pd.to_datetime(row['Datum'], dayfirst=True).date()
                if datum.year == rep.mainReport.year:
                    
                    if str(row['Ertrag']) == 'nan':
                        if 'Betrag' in row and str(row['Betrag']) != 'nan':
                            betrag =  float(row['Betrag'])
                        else:
                            raise ValueError('syserr: todo')
                    else:        
                        betrag =  float(row['Ertrag'])
                    if str(row['Prov.']) != 'nan':
                        prov = float(row['Prov.'])
                    else:
                        prov = 0
                    if row['Typ'] == "Optionen Cash Settlements":
                        symbol = row['Beschreibung']
                    else:
                        symbol = row['Symbol']    
                    if lastsymbol != symbol or lastdatum != datum:
                        if leg:
                            new_items.append(leg)
                        leg = row.to_dict()
                        lastsymbol = symbol
                        lastdatum = datum
                        leg["Ertrag"] = betrag
                        leg["Prov."] = prov
                        continue
                    else:
                        leg["Ertrag"] += betrag
                        leg["Prov."] += prov
            if leg:
                new_items.append(leg)
            if len(new_items) > 0:
                df = pd.DataFrame(new_items)
                
        
        for index, row in df.iterrows():
            datum = pd.to_datetime(row['Datum'], dayfirst=True).date()
            if datum.year == rep.mainReport.year:
                if row['Typ'] == "Optionen Cash Settlements":
                    symbol = row['Beschreibung']
                else:
                    symbol = row['Symbol']    
                
                if str(row['Ertrag']) == 'nan':
                    if 'Betrag' in row and str(row['Betrag']) != 'nan':
                        betrag =  float(row['Betrag'])
                    else:
                        raise ValueError('syserr: todo')
                else:        
                    betrag =  float(row['Ertrag'])
                waehrung = row['W&auml;hrung']
                
                if self.optionsErtrag=='zins' or row['Typ'] == "Optionen Cash Settlements":
                    if betrag == 0:
                        continue
                    typ = 'Zinsen' if betrag>0 else 'Zinsbelastung'
                else:
                    if row['Menge'] > 0:
                        typ = 'Kauf' 
                    elif row['Menge'] < 0: 
                        typ = 'Verkauf' 
                    else:
                        continue
                if str(row['Prov.']) != 'nan':
                    prov = float(row['Prov.'])
                else:
                    prov = 0
                (name,ref,vdelta,tdelta) = self.findppTrade(symbol,datum,betrag,waehrung,typ,0.01*abs(betrag) if self.optionsErtrag=='zins' else prov)
                if self.optionsErtrag=='zins' or row['Typ'] == "Optionen Cash Settlements":
                    if ref != None:
                        if vdelta != 0:
                            
                            self.ppimport.append((name,'vdelta',row['Datum'],betrag,waehrung,typ,'',symbol,ref,''))
                        if tdelta != 0:
                            self.ppimport.append((name,'tdelta',row['Datum'],betrag,waehrung,typ,'',symbol,ref,''))
                    else:
                        self.ppimport.append((name,'ertrag',row['Datum'],betrag,waehrung,typ,'',symbol,None,''))
                    
                    if prov!=0:
                        self.ppimport.append((name,'prov',row['Datum'],prov,waehrung,'Gebuehren','',symbol,None,''))
                else:
                    if ref != None:
                        if tdelta != 0:
                            self.ppimport.append((name,'tdelta',row['Datum'],betrag,waehrung,typ,'Option '+symbol,'',ref,''))
                        if vdelta != 0 and vdelta != prov:
                            self.ppimport.append((name,'vdelta',row['Datum'],betrag,waehrung,typ,'Option '+symbol,'',ref,''))
                            if prov!=0:
                                
                                self.ppimport.append((name,'prov',row['Datum'],prov,waehrung,'Gebuehren','','Option '+symbol,None,''))
                        continue
                    
                    betrag +=  prov
                    (name,ref,vdelta,tdelta) = self.findppTrade(row['Symbol'],datum,betrag,waehrung,typ,0.01*abs(betrag))
                    if ref != None:
                        if vdelta != 0:
                            self.ppimport.append((name,'vdelta',row['Datum'],betrag,waehrung,typ,'Option '+symbol,'',ref,''))
                        if tdelta != 0:
                            self.ppimport.append((name,'tdelta',row['Datum'],betrag,waehrung,typ,'Option '+symbol,'',ref,''))
                        continue
                    
                    self.ppimport.append((name,'ertrag',row['Datum'],betrag-prov,waehrung,typ,'Option '+symbol,'',None,abs(row['Menge'])))
                    
                    if prov!=0:
                        self.ppimport.append((name,'prov',row['Datum'],prov,waehrung,'Gebuehren','','Option '+symbol,None,''))


    def ppImport(self,name,typ):
        if self.r[name].ertrag == None:
            return
        df = self.r[name].pdReport
        for index, row in df.iterrows():           
            datum = pd.to_datetime(row['Datum'], dayfirst=True).date()
            if datum.year == rep.mainReport.year:
                
                
                betrag =  float(row['Betrag'])
                waehrung = row['W&auml;hrung']
                
                symbol = ''
                menge = ''
                if typ == 'Dividende' or typ == 'Steuern':
                    splitting = re.split(r'\W+',row['Beschreibung'])
                    if len(splitting)>3 and splitting[2]=='Bardividende':
                        symbol = splitting[0]
                        isin = splitting[1]
                        ppsymbol('',symbol,'',isin)
                        if typ == 'Dividende':
                            try:
                                einzeldividende = float(splitting[4])
                                einzeldividendeNachkomma = splitting[5]
                                try:
                                    einzeldividendeNachkomma = float(einzeldividendeNachkomma) / (10 ** len(einzeldividendeNachkomma))
                                except:
                                    einzeldividendeNachkomma = 0
                                einzeldividende += einzeldividendeNachkomma
                                menge = abs(round(betrag/einzeldividende,0))
                            except:
                                pass
                ltyp = typ
                if typ == "Gebuehren" and betrag > 0:
                    ltyp = 'Gebuehrenerstattung'
                if typ == "Steuern" and betrag > 0:
                    ltyp = 'Steuerrueckerstattung'
                (name,ref,vdelta,tdelta) = self.findppTrade(symbol,datum,betrag,waehrung,ltyp,0.01*abs(betrag))
                if ref != None:
                    if vdelta > 0:
                        self.ppimport.append((name,'vdelta',row['Datum'],betrag,waehrung,ltyp,symbol,row['Beschreibung'],ref,menge))
                    if tdelta > 0:
                        self.ppimport.append((name,'tdelta',row['Datum'],betrag,waehrung,ltyp,symbol,row['Beschreibung'],ref,menge))
                    continue
                self.ppimport.append((name,'ertrag',row['Datum'],betrag,waehrung,ltyp,symbol,row['Beschreibung'],None,menge))
        
    def checkProvision2ndLoop(self):
        self.dfppImport['ref'] = self.dfppImport.index
        self.dfppImport['ref'] = self.dfppImport['ref'].astype(str)
        self.dfppImport['ref'] = 'ppKonto_' + self.dfppImport['ref']
        dfprov = self.dfppImport[self.dfppImport['Typ'] == 'Gebuehren']
        dfprov = dfprov.sort_values(by=['Name','Datum'])
        
        i=0
        c=0
        j = None
        p = None
        dump = False
        name = None
        dellist = []
        index_list = dfprov.index
        while i < dfprov.index.size:
            if dfprov.iloc[i]['Name'] != name:
                name = dfprov.iloc[i]['Name']
                if name != None:
                    p = rep.mainReport.data.ppKonto[name].sort_values(by=['Datum'])
                    p = p[p['Typ'] == 'Gebuehren']
                    c = p.columns.get_loc('link')
                    plen = p.index.size
                    j=0
            if name == None:
                return
            item = index_list[i]           
            datum = dfprov.iloc[i]['Datum']
            betrag = abs(float(dfprov.iloc[i]['Betrag']))               
            if dump:
                ref = dfprov.iloc[i]['ref']
                print('tocheck',name,i,datum,betrag,ref,dfprov.iloc[i].to_dict())
            size = p.index.size
            tdelta_min = 1000
            index_min = j
            while j < size:
                row = p.iloc[j]
                if dump:
                    print('data',j,p.index.values[j],name,row.to_dict())
                tdelta = abs(int((row['Datum'] - datum) / timedelta(days=1)))
                if tdelta == 0 or tdelta > tdelta_min: 
                    lo = [index_min]                   
                    for k in [1,-1,2,-2,3,-3,4,-4,5,-5]:
                        l = index_min + k
                        l = max(0,l)
                        l = min(l,size-1)
                        if not l in lo:
                            lo.append(l)                        
                    for k in lo:
                        row = p.iloc[k]
                        wert = abs(float(row['Wert']))
                        rdatum = row['Datum']
                        link = row['link']
                        tdelta = abs(int((rdatum - datum) / timedelta(days=1)))
                        if dump:
                            print('  comparing',k,datum,'=>?',rdatum,betrag,'=>?',wert,"tdelta=",tdelta,"link=",link)
                        if wert >= betrag and tdelta<6:                               
                            if link is None:
                                ix = int(row['ref'].split('_')[-1])
                                if dump:
                                    print('hit',k,ix,1)
                                self.setppLink(name,self.dfppImport.loc[item]['Notiz'],ix,1)
                                p.iat[k,c] = 1
                                if tdelta == 0:
                                    dellist.append(item)
                                else:
                                    self.dfppImport.at[item,'Kennung'] = 'tdelta'
                                    self.dfppImport.at[item,'link'] = p.iloc[k]['ref']
                                break
                            else:
                                if wert/betrag == int(wert/betrag) and (link+1) * betrag<=wert:
                                    p.iat[k,c] = link+1 
                                    if dump:
                                        print('hit',k,link+1)
                                    if tdelta == 0:
                                        dellist.append(item)
                                    else:
                                        self.dfppImport.at[item,'Kennung'] = 'tdelta'
                                        self.dfppImport.at[item,'link'] = p.iloc[k]['ref']
                                    break
                            
                    j = index_min
                    break
                else:
                    tdelta_min = tdelta
                    index_min = j
                    j += 1
            i += 1    
        self.dfppImport = self.dfppImport.drop(index=dellist)

    def setHinweis(self,ref,hinweis,index=None):
        h = ''
        if index != None:
            r = self.dfppImport.at[index,'ref']
            if ref != r:
               raise ValueError('syserr: todo') 
            id = index
            h = self.dfppImport.at[id,'Hinweis']
        else:
            item = self.dfppImport[self.dfppImport['ref'] == ref]
            if item.index.size == 1:
                id = item.index[0]
                h = item['Hinweis'].values[0]
            else:
                raise ValueError('syserr: todo %d'%item.index.size)
        if len(h) == 0:
            h = hinweis
        else:
            if hinweis[0] == ' ':
                h = h +', '+hinweis
            else:
                h = hinweis +', '+ h
        self.dfppImport.at[id,'Hinweis']=h
        

    def sortResults(self):
        
        cols = ['Name','Datum','Typ','Wert','Buchungswaehrung','Steuern','Stueck','ISIN','WKN','Ticker-Symbol','Wertpapiername','Notiz','ref','link','Waehrung Bruttobetrag']
        self.dfppImport = self.dfppImport.rename(columns={"Betrag" : "Wert" , "Waehrung" : 'Buchungswaehrung'})
        names = list(rep.mainReport.data.ppKonto)
        if len(names) == 0:
            
            a = [''] * 15
            p = pd.DataFrame.from_records([a],columns=cols)
            self.dfppImport = pd.concat([p,self.dfppImport],ignore_index=True) 
            self.dfppImport = self.dfppImport.drop([0])
        else:
            for name in names:
                p = rep.mainReport.data.ppKonto[name]
                p['Name'] = name
                p['Typ'] = p['Typ'].replace('Gebuehren','Gebühren')
                if not p.empty:
                    self.dfppImport = pd.concat([p,self.dfppImport],ignore_index=True) 
        c = self.dfppImport.columns
        ac = [element for element in cols if element not in c]
        for newcol in ac:
            self.dfppImport[newcol] = ''
        self.dfppImport.fillna('', inplace=True)
        self.dfppImport = self.dfppImport.sort_values(by=['Name','Datum'])
        self.dfppImport.insert(4,'Hinweis','')
        self.dfppImport['Typ'] = self.dfppImport['Typ'].replace('Gebuehrenerstattung','Gebührenerstattung')
        self.hlist = []
        
        for index,row in self.dfppImport.iterrows():
            self.dfppImport.at[index,'Typ'] = self.escape(row['Typ'])
            self.dfppImport.at[index,'Notiz'] = self.escape(row['Notiz'])
            if row['Typ'] == 'Dividende' and len(row['Ticker-Symbol']) == 0:
                notiz = row['Notiz']
                symbol = ''
                for k in ppsymbol.slist:
                    if len(k) > 0 and k in notiz:
                        symbol = k
                        break
                self.dfppImport.at[index,'Ticker-Symbol'] = symbol
            else:
                symbol = row['Ticker-Symbol']
                
            if len(symbol)>0 and symbol in ppsymbol.slist:
                ps = ppsymbol.slist[symbol]
                if len(row['Wertpapiername']) == 0:                    
                    self.dfppImport.at[index,'Wertpapiername'] = ps.name
                    row['Wertpapiername'] = ps.name
                if len(row['ISIN']) == 0:
                    self.dfppImport.at[index,'ISIN'] = ps.isin
                if len(row['WKN']) == 0:
                    self.dfppImport.at[index,'WKN'] = ps.wkn
                if len(row['Waehrung Bruttobetrag']) == 0:
                    self.dfppImport.at[index,'Waehrung Bruttobetrag'] = ps.waehrung
            
            
            self.dfppImport.at[index,'Wertpapiername'] = self.escape(row['Wertpapiername'])
            ref = row['ref']
            if ref[:8] == 'ppKonto_' :
                
                if row['Kennung'] == 'tdelta':
                    datum = row['Datum'].strftime("%d.%m.%Y")
                    link = row['link']
                    self.setHinweis(link, " abweichendes Datum %s"%datum)
                    self.setHinweis(ref, 'ausgeblendet',index)
                    self.hlist.append(index)
                if row['Kennung'] == 'vdelta':
                    wert = str(round(float(row['Wert']),2))
                    link = row['link']
                    self.setHinweis(link, " abweichender Wert %s"%wert)
                    self.setHinweis(ref, 'ausgeblendet',index)
                    self.hlist.append(index)
                if row['Kennung'] == 'ertrag':
                    self.setHinweis(ref, 'neu',index)
                if row['Kennung'] == 'prov':
                    self.setHinweis(ref, 'neu',index)                            
            else:
                
                if row['link'] != '':
                    self.setHinweis(ref, "zugeordnet",index)   
        
        for index,row in self.dfppImport.iterrows():
            if row['ref'][:8] != 'ppKonto_' :
                
                if row['link'] == '' and row['Kennung'] == '':
                    self.setHinweis(row['ref'], 'nicht zugeordnet',index)
            try:
                wert = float(row['Wert'])
            except:
                print(row.to_dict())
                raise ValueError('syserr: todo')
            self.dfppImport.at[index,'Wert'] = wert
        self.dfppImport['Typ'] = self.dfppImport['Typ'].replace({'rueck':'r&uuml;ck','buehr':'b&uuml;hr'},regex=True)
        
    
    def changeKVdates(self):
        
        vklist = {}
        for index,row in self.dfppImport.iterrows():        
            if row['Ticker-Symbol'].find('Option') == 0:
                vklist[index] = (row['Ticker-Symbol'],row['Typ'],row['Datum'])
        keys = list(vklist)
        for i in range(0,len(keys)):
            (symbol1,typ1,datum1) = vklist[keys[i]]
            if typ1 == 'Verkauf':
                for j in range(i+1,len(keys)):
                    (symbol2,typ2,datum2) = vklist[keys[j]]
                    if typ2 == 'Kauf' and symbol1 == symbol2:
                        self.dfppImport.at[keys[i],'Datum'] = datum2
                        self.dfppImport.at[keys[j],'Datum'] = datum1   
                        break
        self.dfppImport = self.dfppImport.sort_values(by=['Name','Datum'])
        
    def creatHTMLReport(self):
        tablelist = []
        filelist = list(rep.mainReport.data.ppKonto)
        if len(filelist) == 0:
            self.dfppImport['Name'] = 'Neues-Konto-' + self.dfppImport['Buchungswaehrung']           
            filelist = set(self.dfppImport['Name'].to_list())            
        for f in filelist:
            df = self.dfppImport.copy()
            df = df.drop(self.hlist)
            df = df[df['Name'] == f].copy()
            df = df.rename(columns={'Buchungswaehrung':'Buchungsw&auml;hrung'})
            df = df.rename(columns={'Stueck':'St&uuml;ck'})   

            dfh = df.copy()
            dfs = dfh.style.hide()\
                    .format(precision=2, decimal=",")\
                    .set_properties(**{'text-align': 'right'}, subset=['Wert'])\
                    .hide(subset=['link','Name','Kennung','ref','Steuern','St&uuml;ck','Waehrung Bruttobetrag'], axis=1)\
                    .apply(rep.mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
            htmls = dfs.to_html().replace('<table ','<table class="table" ')
            headline = '<h4><strong>&Uuml;bersicht aller Hinweise zu '+self.escape(f)+'</strong></h4>'
            tablelist.append((htmls,headline)) 

            dlist = []
            c=0
            for index,row in df.iterrows():
                if row['Hinweis'].find('abweichend') < 0 and row['Hinweis'].find('nicht zugeordnet')<0:
                    dlist.append(index)
                else:
                    c += 1
            if c>0:
                dfh = df.copy()
                dfs = dfh.style.hide()\
                        .format(precision=2, decimal=",")\
                        .set_properties(**{'text-align': 'right'}, subset=['Wert'])\
                        .hide(dlist)\
                        .hide(subset=['link','Name','Kennung','ref'], axis=1)\
                        .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
                htmls = dfs.to_html().replace('<table ','<table class="table" ')
                headline = '<h4><strong>&Uuml;bersicht manueller Anpassungen in '+self.escape(f)+'</strong></h4>'
                tablelist.append((htmls,headline)) 
            
            dlist = []
            c=0
            for index,row in df.iterrows():
                if row['Hinweis'].find('neu') < 0:
                    dlist.append(index)
                else:
                    c += 1
            if c>0:
                dfh = df.copy()
                dfs = dfh.style.hide()\
                        .format(precision=2, decimal=",")\
                        .set_properties(**{'text-align': 'right'}, subset=['Wert'])\
                        .hide(dlist)\
                        .hide(subset=['link','Name','Kennung','ref','Hinweis'], axis=1)\
                        .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
                htmls = dfs.to_html().replace('<table ','<table class="table" ')
                headline = '<h4><strong>Neue Buchungen, in '+self.escape(f)+' zu importieren</strong></h4>'
                tablelist.append((htmls,headline)) 
                dfh = dfh.drop(columns=['link','Name','Kennung','ref','Hinweis'])
                dfh = dfh.drop(dlist)
                dfh = dfh.rename(columns={'St&uuml;ck':'Stück','Buchungsw&auml;hrung':"Buchungswährung","Waehrung Bruttobetrag":"Währung Bruttobetrag"})
                dfh['Typ'] = dfh['Typ'].replace({"Geb&uuml;hren": "Gebühren",'r&uuml;ckerstattung':'rückerstattung'},regex=True)
                dfh['Wert'] = abs(round(dfh['Wert'].astype(float),2))
                
                dfh['Gebühren'] = 0.0
                dfh['Wechselkurs'] = 1.0
                dfh['Konto'] = f
                dfh['Bruttobetrag'] = dfh['Wert']   
                dfh['Uhrzeit'] = '09:00:00'
                lastDate = None
                lastWert = None
                lastTime = datetime.strptime("09:00:00",'%H:%M:%S')
                for index,row in dfh.iterrows():
                    if lastDate == row['Datum'] and lastWert == row['Wert']:
                        lastTime += timedelta(hours=1)
                        dfh.at[index,'Uhrzeit'] = lastTime.strftime("%H:%M:%S")
                    else:
                        lastTime = datetime.strptime("09:00:00",'%H:%M:%S')
                    lastDate = row['Datum']
                    lastWert = row['Wert']                    
                    gross_currency = row['Währung Bruttobetrag']
                    booking_currency = row['Buchungswährung']
                    wert = float(row['Wert'])
                    
                    gross_currency, kurs, bruttobetrag = calculate_pp_gross(
                        wert,
                        gross_currency,
                        booking_currency,
                        row['Datum'],
                        rep.mainReport.getEURRate
                    )
                    dfh.at[index,'Währung Bruttobetrag'] = gross_currency
                    dfh.at[index,'Wechselkurs'] = kurs
                    dfh.at[index,'Bruttobetrag'] = bruttobetrag

                        
                    if isinstance(row['Stück'],str) and len(row['Stück'])>0:
                        dfh.at[index,'Stück'] = int(row['Stück'])
                    if isinstance(row['Stück'],float):
                        dfh.at[index,'Stück'] = int(row['Stück'])
                    ticker_symbol = row['Ticker-Symbol']
                    wertpapiername = row['Wertpapiername']
                    notiz = row['Notiz']
                    
                    for key in ruml_dict:
                        ticker_symbol = ticker_symbol.replace(key, ruml_dict[key])
                        wertpapiername = wertpapiername.replace(key, ruml_dict[key])
                        notiz = notiz.replace(key, ruml_dict[key])
                    
                    dfh.at[index,'Ticker-Symbol'] = ticker_symbol
                    dfh.at[index,'Wertpapiername'] = wertpapiername
                    dfh.at[index,'Notiz'] = notiz                        
                
                
                
                path = rep.mainReport.data.reportPath+f+'_ppimport.csv'
                dfh.to_csv(path, index=False, sep=';',float_format='%.5f',decimal=',')       
                
                
            rep.mainReport.data.writeHTML_ppReport('ppuebersicht',tablelist)

        
    def createPortPerfReport(self,optionsErtrag,datumWechsel):
        self.optionsErtrag = optionsErtrag 
        self.datumWechsel = datumWechsel 
        
        
        for f in rep.mainReport.data.ppKonto:
            df = rep.mainReport.data.ppKonto[f]
            delidx = []
            new_data = {'ref':[],'link':[]}
            for index, row in df.iterrows():
                if row['Datum'].year != rep.mainReport.year:
                    delidx.append(index)  
                elif row['Typ'].find('Umbuchung') >= 0:
                    delidx.append(index)
                else:
                    new_data['ref'].append(f+'_'+str(index))
                    new_data['link'].append(None)
                if len(row['ISIN'])>0 or len(row['WKN'])>0 or len(row['Ticker-Symbol'])>0:
                    ppsymbol(
                        row['Wertpapiername'],
                        row['Ticker-Symbol'],
                        row['WKN'],
                        row['ISIN'],
                        row['Waehrung Bruttobetrag'])            
            rep.mainReport.data.ppKonto[f] = df.drop(delidx)
            for key in new_data:
                rep.mainReport.data.ppKonto[f][key] = new_data[key]
    
        
        self.ppImportSecurities('Aktien')                
        self.ppImportSecurities('Anleihen')                
        self.ppImportSecurities('US-Schatzanweisung')                
        self.ppImportSecurities('Treasury Bills')                
        self.ppImportSecurities('Optionsscheine')                
        self.ppImportSecurities('CFDs')                
        self.ppImportSecurities('Forex-CFDs')                
        self.ppImportOptionen('Optionen')
        self.ppImportOptionen('Futures')
        self.ppImport('Dividenden','Dividende')
        self.ppImport('Ausgleichszahlungen','Dividende')
        self.ppImport('Broker-Habenzinsen','Zinsen')
        self.ppImport('Broker-Sollzinsen','Zinsbelastung')
        self.ppImport('Sonstige Gebuehren','Gebuehren')
        self.ppImport('Quellensteuer','Steuern')
        self.dfppImport = pd.DataFrame.from_records(self.ppimport, columns=['Name','Kennung','Datum','Betrag','Waehrung','Typ','Ticker-Symbol','Notiz','link','Stueck'])
        self.dfppImport['Datum'] = pd.to_datetime(self.dfppImport['Datum'],dayfirst=True).dt.date
        self.checkProvision2ndLoop()
        self.sortResults()
        if self.optionsErtrag != 'zins' and self.datumWechsel:
            self.changeKVdates()
        self.creatHTMLReport()
                
def createPortPerfReport(reports,optionsErtrag=None,DatumWechsel=True):
    ppr = ppReport(reports)
    if optionsErtrag != None:        
        ppr.createPortPerfReport(optionsErtrag,DatumWechsel)
