import pandas as pd
import numpy as np
from datetime import date, datetime, timedelta
from mainreport import mainReport
from splits import splits

dbgSym = '___None___'

LOT_TOLERANCE = 1e-9


class security:

    def __init__(self,name,count,priceDevisen,priceEUR,dat,provision):
        self.name = name
        self.count = count
        self.priceEUR = priceEUR
        self.priceDevisen = priceDevisen
        self.prov = provision
        self.dat = dat

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name},{self.count},{self.priceDevisen},{self.priceEUR},{self.dat})"

class depot:
    
    def __init__(self):
        self.securities = {}
        self.lastSplit = {}

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.securities})"

    def findSecurities(self,name,dat):
        
        if name in self.securities:
            trades = self.securities[name]
            i = 0
            while i<len(trades):
                if trades[i].dat == dat:
                    
                    return trades[i].count
                i += 1
        return 0

    def hasOppositePosition(self,name,count):
        if count == 0 or name not in self.securities:
            return False
        return any(lot.count * count < 0 for lot in self.securities[name])

    def tradeRoute(self,name,count,code):
        has_close = code.find('C') >= 0
        has_open = code.find('O') >= 0
        
        
        
        
        if self.hasOppositePosition(name,count):
            return 'close'
        if has_close and not has_open:
            return 'close'
        if has_open:
            return 'open'
        return None

    def _cleanupZeroLots(self,name):
        if name not in self.securities:
            return []
        removed = [lot for lot in self.securities[name]
                   if abs(lot.count) <= LOT_TOLERANCE]
        if removed:
            self.securities[name] = [lot for lot in self.securities[name]
                                     if abs(lot.count) > LOT_TOLERANCE]
        return removed

    def getLotDiagnostics(self,name):
        lots = list(self.securities.get(name, []))
        details = [{
            'symbol': lot.name,
            'count': lot.count,
            'date': lot.dat,
            'priceDevisen': lot.priceDevisen,
            'priceEUR': lot.priceEUR,
            'provision': lot.prov,
            'direction': 'Long' if lot.count > 0 else 'Short' if lot.count < 0 else 'Zero',
        } for lot in lots]
        return {
            'symbol': name,
            'lots': details,
            'lot_sum': sum(lot.count for lot in lots),
            'positive_lots': sum(lot.count > 0 for lot in lots),
            'negative_lots': sum(lot.count < 0 for lot in lots),
            'max_abs_count': max((abs(lot.count) for lot in lots), default=0.0),
            'all_within_tolerance': all(
                abs(lot.count) <= LOT_TOLERANCE for lot in lots),
        }

    def _normalizeCountForKnownSplits(self,name,count,dat):
        if name not in self.lastSplit or self.lastSplit[name] is None or dat >= self.lastSplit[name]:
            return count
        split = splits.getSplit(name,dat,self.lastSplit[name]) or {}
        for split_date, factor in split.items():
            if dat < split_date:
                if name == dbgSym:
                    print('    historicalSplit',name,count,'x',factor,'=',count * factor)
                count *= factor
        return count

    def open(self,name,count,priceDevisen,priceEUR,dat,provision,waehrung,ref,tid,kbase,code):
        if name == dbgSym:
            print('open',name,count,dat,priceDevisen,priceEUR,provision)
        count = self._normalizeCountForKnownSplits(name,count,dat)
        self._cleanupZeroLots(name)
        if abs(count) <= LOT_TOLERANCE:
            return 0.0
        st = security(name,count,priceDevisen,priceEUR,dat,provision)
        if name in self.securities:
            self.securities[name].append(st)
        else:
            self.securities[name] = [st]
            self.lastSplit[name] = None
        if name == dbgSym:
            
            print('    Gesamtmenge',self.getUmfang(name))
        if dat.year == mainReport.year:
            reason = 'K'+ref.typ if count>0 else 'V'+ref.typ
            mainReport.devisenKonten[waehrung].secmovement(dat,priceDevisen,priceEUR,ref,tid,reason,kbase,code)
        
        return 0.0
        

    def getUmfang(self,name):
        menge = 0
        if name in self.securities:
            i = 0
            trades = self.securities[name]
            while i<len(trades):
                menge += trades[i].count
                i += 1
        return menge
        
    def getAnzahl(self,name):
        if name in self.securities:
            return len(self.securities[name])
        return 0
    
    def close(self,name,count,priceDevisen,priceEUR,dat,provision,waehrung,ref,tid,kbase,code):
        saldo = 0
        winDevisen = None
        winEUR = None
        openinfo = None
        if name == dbgSym:
            print('close',name,count,dat,priceDevisen,priceEUR)
        if waehrung not in mainReport.devisenKonten:
            return (None, None, None)
        self._cleanupZeroLots(name)
        count = self._normalizeCountForKnownSplits(name,count,dat)
        if abs(count) <= LOT_TOLERANCE:
            return (0.0, 0.0, [])
        if dat.year == mainReport.year and priceDevisen != 0:
            reason = 'K'+ref.typ if count>0 else 'V'+ref.typ
            kurs = priceEUR/priceDevisen
            mainReport.devisenKonten[waehrung].secmovement(dat,priceDevisen,priceEUR,ref,tid,reason,kbase,code)
                
        if name in self.securities:
            trades = self.securities[name]
            
            saldo = count
            if name == dbgSym:
                print('    Close Menge=',saldo)
            i = 0
            winDevisen = 0
            winEUR = 0
            openinfo = []
            close_count = count
            priceppCloseDevisen = priceDevisen/abs(saldo) 
            priceppCloseEUR = priceEUR/abs(saldo)
            if name == dbgSym:
                print('    Close Stückpreis Devisen=',priceppCloseDevisen,'EUR=',priceppCloseEUR)
            while i<len(trades):
                if (saldo > 0 and trades[i].count>0) or (saldo < 0 and trades[i].count<0): 
                    i += 1
                    continue
                count = trades[i].count
                single_priceDevisen = trades[i].priceDevisen/abs(count)
                single_priceEUR = trades[i].priceEUR/abs(count)
                if name == dbgSym:
                    print('    pos',i,'Datum',trades[i].dat,'Stückzahl=',trades[i].count,'Devisen=',trades[i].priceDevisen,'EUR=',trades[i].priceEUR)
                    print('       Einzelpreis Devisen',single_priceDevisen,"EUR", single_priceEUR)
                if abs(saldo) + LOT_TOLERANCE >= abs(count):
                    
                    openinfo.append((trades[i].dat,trades[i].name,trades[i].count,trades[i].priceDevisen,trades[i].priceEUR,trades[i].prov))
                    wd = (priceppCloseDevisen + single_priceDevisen) * abs(count)
                    winDevisen += wd
                    we = (priceppCloseEUR + single_priceEUR) * abs(count)
                    winEUR += we
                    del trades[i]
                    i -= 1
                    saldo += count
                    if abs(saldo) <= LOT_TOLERANCE:
                        saldo = 0
                    count = 0
                else:
                    
                    original_count = count
                    original_priceDevisen = trades[i].priceDevisen
                    original_priceEUR = trades[i].priceEUR
                    original_provision = trades[i].prov
                    matched_fraction = abs(saldo) / abs(original_count)
                    matched_count = -saldo
                    matched_priceDevisen = original_priceDevisen * matched_fraction
                    matched_priceEUR = original_priceEUR * matched_fraction
                    matched_provision = original_provision * matched_fraction
                    openinfo.append((trades[i].dat,trades[i].name,matched_count,matched_priceDevisen,matched_priceEUR,matched_provision))
                    wd = (priceppCloseDevisen + single_priceDevisen) * abs(saldo)
                    winDevisen += wd
                    we = (priceppCloseEUR + single_priceEUR) * abs(saldo)
                    winEUR += we
                    count += saldo
                    if abs(count) <= LOT_TOLERANCE:
                        count = 0
                    trades[i].priceDevisen = original_priceDevisen - matched_priceDevisen
                    trades[i].priceEUR = original_priceEUR - matched_priceEUR
                    trades[i].prov = original_provision - matched_provision
                    trades[i].count = count
                    saldo = 0
                self.securities[name] = trades
                if name == dbgSym:
                    print('       neue Stückzahl',count)
                    print('       Gewinn pro Stück Devisen=',priceppCloseDevisen + single_priceDevisen,'EUR=',priceppCloseEUR + single_priceEUR)
                    print('       Gewinn Devisen=',wd,"EUR=",we)
                    print('       Ges. Gewinn Devisen=',winDevisen,"EUR=",winEUR)
                
                if saldo==0:
                    
                    if name == dbgSym:
                        print('    Gesamtmenge',self.getUmfang(name),' Rest Stück Verkaufssaldo',saldo)
                    self._cleanupZeroLots(name)
                    return (winDevisen,winEUR,openinfo)
                i += 1
        
        if name == dbgSym:
            print('    Gesamtmenge',self.getUmfang(name),' Rest Stück Verkaufssaldo',saldo)

        if saldo != 0:
            if name == dbgSym:
                print('    Rest Stück-Saldo mit Open einbuchen',saldo)
            
            remaining_fraction = abs(saldo) / abs(close_count)
            remaining_provision = provision * remaining_fraction
            
            
            trades.append(security(
                name,
                saldo,
                -saldo * abs(priceppCloseDevisen),
                -saldo * abs(priceppCloseEUR),
                dat,
                remaining_provision
            ))
            self.securities[name] = trades
        self._cleanupZeroLots(name)
        return (winDevisen,winEUR,openinfo)

    def setSplit(self,name,date,split):
        if name == dbgSym:
            print('DepotSetSplit',name,date,split)
        if name not in self.securities:
            return 0
        if self.lastSplit[name] != None and date <= self.lastSplit[name]:
            return 0
        self.lastSplit[name] = date
        trades = self.securities[name]
        ncount = 0 
        i = 0
        size = len(trades)
        while i<size:
            trade = trades[i]
            if trade.dat == 0 or trade.dat < date:
                ncount += trade.count * (split - 1.0)
                if name == dbgSym:
                    print(trade.dat,trade.count,'x',split,'=',trade.count * split)
                self.securities[name][i].count = trade.count * split 
            i += 1
        self._cleanupZeroLots(name)
        return ncount        
