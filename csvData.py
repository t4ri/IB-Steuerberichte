# -*- coding: iso-8859-1 -*-
import csv
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation

import pandas as pd
import numpy as np
import zipfile
import os
import sys
import re
import json
from t4statistic import t4statistic
from io import StringIO
from enum import Enum
from pathlib import Path  
from datetime import date, datetime, timedelta


umlaute_dict = {
    '\\xa4': 'ae',     
    '\\xb6': 'oe',  
    '\\xbc': 'ue',  
    '\\x84': 'Ae',    
    '\\x96': 'Oe',    
    '\\x9c': 'Ue',     
    '\\x9f': 'ss',    
}

supported = ['Transaktionen','Optionen Cash Settlements','Dividenden','Devisen','Quellensteuer','Zahlung anstelle von Dividenden','Broker-Sollzinsen',
             'Uebersicht  zur realisierten und unrealisierten Performance',
             'Broker-Habenzinsen','Sonstige Gebuehren','Forex-G&V-Details','Statement','Transaktionsuebersicht nach Assetklasse',
             'Verleihzinsen', 'Cash-Bericht', 'Kontoinformation', "Ausgleichszahlungen", "Geldtransfers"]

planed = []

not_relevant = ['Nettovermoegenswert','Veraenderung des NAV','Mark-to-Market-Performance-Ueberblick',
                'Offene Positionen','Sicherheiten fuer Darlehen des Kunden','Devisenpositionen',
                'Netto-Aktienpositionsuebersicht','Stock Yield Enhancement Program Securities Lent',
                'Stock Yield Enhancement Program Securities Lent Activity','Zinsen','Gebuehren','Provisionsdetails','Codes', 
                'Uebersicht ueber Ausfuehrungen nach Symbol', 'Aufgelaufene Zinsen']



DIVIDENDEN_SEKTIONEN = ('Dividenden', 'Ausgleichszahlungen', 'Zahlung anstelle von Dividenden')
GELDTRANSFER_SEKTIONEN = ('Einzahlungen & Auszahlungen', 'Kontotransfers', 'Transfers')
CASH_DATUM = ('Valutadatum', 'Abwicklungsdatum', 'Settlement Date', 'Valuta')
KONTO_FELDER = ('Account', 'Konto', 'Konto-ID')
ISIN_IN_TEXT = re.compile(r'^\s*[^()]+\(([A-Z]{2}[A-Z0-9]{9}[0-9])\)')
GEGENBUCHUNG = re.compile(r'\b(?:storno\w*|korrektur\w*|cancel\w*|revers\w*)\b', re.I)


def _betrag(value):
    try:
        num = Decimal(str(value).replace(',', ''))
    except InvalidOperation:
        return None
    return num if num.is_finite() else None


def _cash_period_row(cash, currency, category):
    if cash is None or not {'Waehrungsuebersicht', 'Waehrung', 'info_type'}.issubset(cash.columns):
        return False
    return ((cash['Waehrung'] == currency) & (cash['Waehrungsuebersicht'] == category)
            & (cash['info_type'] == 'Data')).any()


def _zahlung(row):
    text = row.get('_OriginalBeschreibung', row.get('Beschreibung', ''))
    amount = _betrag(row.get('Betrag'))
    if (row.get('info_type') == 'Data' and isinstance(text, str) and text
            and not GEGENBUCHUNG.search(text) and amount is not None and amount > 0
            and pd.notna(row.get('Datum')) and row.get('Waehrung')):
        return row['Waehrung'], row['Datum'], amount, text
    return None


def _buchungskonto(row, default):
    return next((row[field] for field in KONTO_FELDER
                 if isinstance(row.get(field), str) and row[field].strip()), default)


def _periodenIdentitaet(row, konto, day):
    ignored = {'Tid', 'Datum', 'split', *CASH_DATUM, *KONTO_FELDER}
    fields = tuple(sorted((name, str(value)) for name, value in row.items()
                          if name not in ignored and pd.notna(value) and value != ''))
    return _buchungskonto(row, konto), day, fields


class csvData:
    

    def __init__(self,id,year,version,mainreport):
        path = '.'
        if len(id)>1:
            path += '/' + id
        self.csvPath = path + "/csv/"
        self.reportPath = path + "/report/"
        self.dataPath = "./data/"
        self.mainReport = mainreport
        self.reportDataFileList = None
        self.pdReport = None
        self.abr = None
        self.statistic = t4statistic(self)
        self.ibb = {}
        self.ppKonto = {}
        self.yearinfo = {}
        self.kontoZeitraeume = defaultdict(list)
        self.dateibasis = {}
        self.defaultyear = year
        self.saveCSV = False
        self.starttime = datetime.now()
        self.firstdate = date(2020, 1, 2)
        self.dataCheck = False
        self.dfCheck = None
        self.tidcount = 1
        self.version = version
        self.splitbigdata = 1500
        self.timestamp = datetime.today().strftime("%Y%m%d")
        self.kontoID = 1
        self.kontoIDs = []
        self.dividendenDubletten = defaultdict(Counter)
        self.periodenHinweise = Counter()
        self._periodenQuellen = defaultdict(list)
        self._cashPeriodenBelegt = {}
        self._periodenUngeklaert = {}

    def replace_german_umlaute(unicode_string):
        utf8_string = str(unicode_string.encode('utf-8'))[2:-1]  
        for k in umlaute_dict.keys():
            utf8_string = utf8_string.replace(k, umlaute_dict[k])
        utf8_string = re.sub("\\\\x..", '', utf8_string)
        return utf8_string

    def getAllFile(self):
        files = os.listdir(self.csvPath)
        filelist = []
        for f in files:
            if f[-4:] == '.csv':
                path = self.csvPath + f
                filelist.append(path)
            if f[-4:] == '.zip':
                find_csv = False
                try:
                    with zipfile.ZipFile(self.csvPath+f, 'r') as zip_ref:
                        for dateiname in zip_ref.namelist():
                            if dateiname.lower().endswith(".csv") or dateiname.lower().endswith(".jpg"):
                                zip_ref.extract(dateiname, self.csvPath)
                                find_csv = True
                except:
                    raise ValueError('cuserr: Die gesendete Datei %s konnte nicht gelesen werden.'%f) 
                os.remove(self.csvPath+f)
                if not find_csv:
                    raise ValueError('cuserr: In der gesendeten Datei %s sind keine CSV Dateien enthalten.'%f)
                self.getAllFile()
                return

        self.reportDataFileList = filelist

    def setReady(self):
        path = self.reportPath+'ready.txt'
        file = open(path, 'w')  
        runtime = int((datetime.now() - self.starttime).total_seconds())+1
        file.write(str(runtime))
        file.close()     
        print("sys: ready")

    def startenddt(self):
        return [self.yearinfo[self.defaultyear]['startdt'],self.yearinfo[self.defaultyear]['enddt']]

    def storeData(self,data,dt,dataname):
        
        if dataname in dt:
            df = pd.DataFrame(data)
            dt[dataname] = pd.concat([dt[dataname],df],ignore_index=True)      
        else:
            df = pd.DataFrame(data)
            dt[dataname] = df   
            
        
        

    def _dividendenBereinigen(self, dt, year):
        payouts = defaultdict(Counter)
        candidates = defaultdict(list)
        cash = defaultdict(list)
        for _, row in dt.get('Cash-Bericht', pd.DataFrame()).iterrows():
            section = row.get('Waehrungsuebersicht')
            value = _betrag(row.get('Gesamt'))
            if row.get('info_type') == 'Data' and section in DIVIDENDEN_SEKTIONEN and value is not None:
                scope = (_buchungskonto(row, self.kontoID), year, row.get('Waehrung'), section == 'Dividenden')
                cash[scope].append(value)

        transfers = Counter()
        for section in ('Ausgleichszahlungen', 'Zahlung anstelle von Dividenden', 'Dividenden'):
            if section not in dt:
                continue
            seen = set()
            for index, row in dt[section].iterrows():
                day = row.get('Datum')
                value = _betrag(row.get('Betrag'))
                if row.get('info_type') != 'Data' or pd.isna(day) or value is None:
                    continue
                account = _buchungskonto(row, self.kontoID)
                scope = (account, day.year, row.get('Waehrung'), section == 'Dividenden')
                payouts[scope]['total'] += value
                entry = _zahlung(row)
                if entry is None:
                    continue
                match = ISIN_IN_TEXT.match(entry[3])
                key = (account, *entry[:3], match[1]) if match else None
                identity = (account, *entry)
                if identity in seen:
                    candidates[scope].append((section, index, value, False))
                    payouts[scope]['exact'] += value
                    continue
                seen.add(identity)
                if key is not None:
                    if section != 'Dividenden':
                        transfers[key] += 1
                    elif transfers[key]:
                        transfers[key] -= 1
                        candidates[scope].append((section, index, value, True))
                        payouts[scope]['overlap'] += value

        drops = defaultdict(list)
        tolerance = Decimal('0.01')
        for scope, rows in candidates.items():
            _, booking_year, currency, _ = scope
            totals = payouts[scope]
            if len(cash[scope]) == 1:
                original, exact, overlap = (totals[field] for field in ('total', 'exact', 'overlap'))
                expected = cash[scope][0]
                distances = [abs(original - expected), abs(original - exact - expected)]
                overlap_distance = abs(original - exact - overlap - expected)
                if overlap_distance <= tolerance:
                    distances.append(overlap_distance)
                best = min(distances)
                plan = next(i for i, distance in enumerate(distances) if distance <= best + tolerance)
            else:
                plan = 1  
            for section, index, value, overlap in rows:
                if plan == 0 or (overlap and plan == 1):
                    continue
                drops[section].append(index)
                summary = self.dividendenDubletten[self.kontoID, booking_year, currency]
                summary['anzahl'] += 1
                summary['summe'] += value
        for section in DIVIDENDEN_SEKTIONEN:
            if section in dt:
                dt[section] = dt[section].drop(index=drops[section], columns='_OriginalBeschreibung', errors='ignore')

    def _geldtransfers(self, dt):
        pieces = []
        
        seen = Counter()
        for section in GELDTRANSFER_SEKTIONEN:
            if section not in dt:
                continue
            frame = dt.pop(section)
            required = {'info_type', 'Waehrung', 'Betrag'}
            if not required.issubset(frame.columns):
                continue  
            dates = [pd.to_datetime(frame[name], errors='coerce') for name in (*CASH_DATUM, 'Datum', 'Transferdatum')
                     if name in frame]
            if not dates:
                continue
            days = dates[0]
            for fallback in dates[1:]:
                days = days.fillna(fallback)
            days = days.dt.date
            occurrence = Counter()
            selected = []
            for index, row in frame.iterrows():
                currency, value = row['Waehrung'], _betrag(row['Betrag'])
                if (row['info_type'] != 'Data' or not isinstance(currency, str)
                        or not re.fullmatch(r'[A-Z]{3}', currency)
                        or currency == 'EUR' or value is None or not value or pd.isna(days.at[index])):
                    continue
                if (section == 'Transfers' and row.get('Vermoegenswertkategorie')
                        not in (None, '', 'Cash', 'Devisen', 'Bargeld')):
                    continue
                key = (_buchungskonto(row, self.kontoID), currency, days.at[index], value,
                       row.get('Beschreibung', ''))
                occurrence[key] += 1
                if occurrence[key] <= seen[key]:
                    continue
                selected.append({'info_type': 'Data', 'Waehrung': currency, 'Datum': days.at[index],
                                 'Tid': row['Tid'], 'Betrag': float(value)})
            seen |= occurrence
            if selected:
                pieces.append(pd.DataFrame(selected))
        if pieces:
            dt['Geldtransfers'] = pd.concat(pieces, ignore_index=True)

    def _cashPerioden(self, dt, year):
        period = self.yearinfo.get(year)
        if period is None:
            return
        for section in ('Transaktionen', 'Quellensteuer'):
            frame = dt.get(section)
            if frame is None or 'Datum' not in frame:
                continue
            scope = (self._quellDatei, year)
            group = (self.kontoID, section)
            self._periodenQuellen[group].append((scope, frame))
            dates = [pd.to_datetime(frame[name], errors='coerce') for name in CASH_DATUM if name in frame]
            nominal_years = frame['Datum'].map(lambda day: day.year if pd.notna(day) else None)
            candidates = nominal_years.notna() & nominal_years.ne(year)
            for series in dates:
                cash_years = series.dt.year
                candidates |= cash_years.notna() & nominal_years.ne(cash_years)
            for index, row in frame[candidates].iterrows():
                day = row['Datum']
                currency = row.get('Waehrung', '')
                if (row.get('info_type') != 'Data' or pd.isna(day) or currency in ('', 'EUR')
                        or (section == 'Transaktionen' and row.get('DataDiscriminator') != 'Order')):
                    continue
                cash_dates = {series.at[index].date() for series in dates if pd.notna(series.at[index])}
                effective = next(iter(cash_dates)) if len(cash_dates) == 1 else pd.NaT
                if section == 'Transaktionen':
                    amount = _betrag(row.get('Erloes'))
                    category = ('Handelsgeschaefte (Verkaeufe)' if amount > 0 else 'Handelsgeschaefte (Kaeufe)') if amount else None
                else:
                    category = 'Quellensteuer'
                
                
                proven = (pd.notna(effective) and effective.year != day.year and effective.year == year
                          and period['startdt'] <= effective <= period['enddt']
                          and category is not None and _cash_period_row(dt.get('Cash-Bericht'), currency, category))
                if proven:
                    self._cashPeriodenBelegt[row['Tid']] = group, day, effective
                    frame.at[index, 'Datum'] = effective
                elif day.year != year or any(cash_date.year != day.year for cash_date in cash_dates):
                    notices = [(self.kontoID, notice_year) for notice_year in {day.year, year}]
                    self._periodenUngeklaert[row['Tid']] = notices
                    self.periodenHinweise.update(notices)

    def _doppeltePeriodenEntfernen(self):
        proven = getattr(self, '_cashPeriodenBelegt', {})
        sources = getattr(self, '_periodenQuellen', {})
        days = defaultdict(set)
        for group, nominal, effective in proven.values():
            days[group].update((nominal, effective))
        matches = defaultdict(lambda: defaultdict(list))
        for group, candidate_days in days.items():
            for scope, frame in sources[group]:
                for _, row in frame[frame['Datum'].isin(candidate_days)].iterrows():
                    tid = row['Tid']
                    nominal = proven[tid][1] if tid in proven else row['Datum']
                    identity = _periodenIdentitaet(row, group[0], nominal)
                    matches[group, identity][scope].append(tid)
        sources.clear()

        drops = set()
        for by_scope in matches.values():
            if len(by_scope) < 2:
                continue
            ordered = sorted(by_scope.values(), key=lambda rows: -sum(tid in proven for tid in rows))
            if not any(tid in proven for tid in ordered[0]):
                continue
            
            maximum = max(map(len, ordered))
            for pos in range(maximum):
                occurrences = [rows[pos] for rows in ordered if pos < len(rows)]
                drops.update(occurrences[1:])
        if not drops:
            return
        for tid in drops:
            self.periodenHinweise.subtract(self._periodenUngeklaert.pop(tid, ()))
        for year_data in self.ibb.values():
            for sections in year_data.values():
                for section in ('Transaktionen', 'Quellensteuer'):
                    if section in sections:
                        rows = sections[section]
                        sections[section] = rows[~rows['Tid'].isin(drops)].reset_index(drop=True)

    def prepareData(self,dt,hcode):
        if 'Statement' in dt:
            year = self.getYear(dt['Statement'])
        else:
            raise ValueError('cuserr: Kein Statement im Dateikopf in gefunden')
        
        if 'Kontouebersicht' in dt and set(dt).issubset({'Statement', 'Kontouebersicht'}):
            return year
        period = getattr(self, 'yearinfo', {}).get(year)
        if period is not None:
            self.kontoZeitraeume[self.kontoID, year].append((period['startdt'], period['enddt']))
        
        
        for t in dt:
            if 'Datum/Zeit' in dt[t]:
                for index,row in dt[t].iterrows():
                    
                    dat = row['Datum/Zeit']
                    if len(dat) == 10:
                        dt[t].at[index,'Datum/Zeit'] = dat + " 00:00:00"
                dt[t]['Datum'] = pd.to_datetime(dt[t]['Datum/Zeit'].replace("", pd.NA),format="%Y-%m-%d %H:%M:%S", errors='coerce').dt.date
                dt[t]['Zeit'] = pd.to_datetime(dt[t]['Datum/Zeit'].replace("", pd.NA),format="%Y-%m-%d %H:%M:%S", errors='coerce').dt.time
            elif 'Datum' in dt[t]:
                dt[t]['Datum'] = pd.to_datetime(dt[t]['Datum'], errors='coerce').dt.date
                dt[t]['Zeit'] = pd.to_datetime(dt[t]['Datum'].replace("", pd.NA),format="%Y-%m-%d 00:00:00", errors='coerce').dt.time
        try:
            if 'Transaktionen' in dt:
                dt['Transaktionen']['split'] = None
                
            if 'Forex-G&V-Details' in dt:
                dt['Forex-G&V-Details'] = dt['Forex-G&V-Details'][dt['Forex-G&V-Details']['Vermoegenswertkategorie'] == 'Devisen']
                
        except:
            raise ValueError('cuserr: Die gesendete Datei enth&auml;lt unbekannte Datenformate.') 
        
        if 'Stock Yield Enhancement Program Securities Lent Interest Details' in dt:
            if 'Verleihzinsen' in dt:
                dt['Verleihzinsen'] = pd.concat([dt['Verleihzinsen'], dt['Stock Yield Enhancement Program Securities Lent Interest Details']], ignore_index=True)
            else:
                dt['Verleihzinsen'] = dt['Stock Yield Enhancement Program Securities Lent Interest Details']
            del dt['Stock Yield Enhancement Program Securities Lent Interest Details']
        if 'Stock Yield Enhancement Program Securities Lent Fee Details' in dt:
            if 'Verleihzinsen' in dt:
                dt['Verleihzinsen'] = pd.concat([dt['Verleihzinsen'], dt['Stock Yield Enhancement Program Securities Lent Fee Details']], ignore_index=True)
            else:
                dt['Verleihzinsen'] = dt['Stock Yield Enhancement Program Securities Lent Fee Details']
            del dt['Stock Yield Enhancement Program Securities Lent Fee Details']
        if any(section in dt for section in DIVIDENDEN_SEKTIONEN):
            self._dividendenBereinigen(dt, year)
        if "Zahlung anstelle von Dividenden" in dt:
            replacement = dt.pop("Zahlung anstelle von Dividenden")
            if 'Ausgleichszahlungen' in dt:
                replacement = pd.concat((dt['Ausgleichszahlungen'], replacement), ignore_index=True)
            dt['Ausgleichszahlungen'] = replacement
        if any(section in dt for section in GELDTRANSFER_SEKTIONEN):
            self._geldtransfers(dt)
        if any(section in dt for section in ('Transaktionen', 'Quellensteuer')):
            self._cashPerioden(dt, year)
        if 'Verleihzinsen' in dt:
            dt['Verleihzinsen']['Datum'] = pd.to_datetime(dt['Verleihzinsen']['Abwicklungsdatum']).dt.date
            dt['Verleihzinsen']['Beschreibung'] = "Wertpapierleihzinsen " + dt['Verleihzinsen']['Symbol']
            if 'Zinsen An den Kunden gezahlt' in dt['Verleihzinsen']:
                dt['Verleihzinsen']['Betrag'] = dt['Verleihzinsen']['Zinsen An den Kunden gezahlt']            
            elif 'Netto-Verleihgebuehr An den Kunden gezahlt' in dt['Verleihzinsen']:
                dt['Verleihzinsen']['Betrag'] = dt['Verleihzinsen']['Netto-Verleihgebuehr An den Kunden gezahlt']   
            else:
                raise ValueError('syserr: unknown lent value')
                
        if self.kontoID not in self.ibb:
            self.ibb[self.kontoID] = {}
            if self.kontoID not in self.kontoIDs:
                self.kontoIDs.append(self.kontoID)
        if year not in self.ibb[self.kontoID]:
            self.ibb[self.kontoID][year] = {}
        self.ibb[self.kontoID][year]['hcode'] = hcode
        for d in dt:   
            if d in planed:
                continue
            if d in not_relevant:
                continue
            if d not in supported:
                print('sys: new item', d)
                continue
            rmlist = []
            newyears = {}
            for index, row in dt[d].iterrows():  
                if 'Datum' in row and str(row['Datum']) != 'NaT':   
                    y = int(row['Datum'].strftime("%Y"))
                    if y != year:
                        rmlist.append(index)
                        if y not in newyears:
                            newyears[y] = []
                        newyears[y].append(index)
            
            if len(rmlist)>0:
                for y in newyears:
                    if y in self.ibb[self.kontoID]:
                        if d in self.ibb[self.kontoID][y]:                                
                            self.ibb[self.kontoID][y][d] = pd.concat([self.ibb[self.kontoID][y][d],dt[d].loc[newyears[y]]],ignore_index=True)
                        else:
                            self.ibb[self.kontoID][y][d] = dt[d].loc[newyears[y]]
                    else:
                        self.ibb[self.kontoID][y] = {}
                        self.ibb[self.kontoID][y][d] = dt[d].loc[newyears[y]]
                    
                dt[d] = dt[d].drop(rmlist)
            
            if d in self.ibb[self.kontoID][year]:
                self.ibb[self.kontoID][year][d] = pd.concat([self.ibb[self.kontoID][year][d],dt[d]],ignore_index=True)
            else:
                self.ibb[self.kontoID][year][d] = dt[d]  
            
        return year
        
    
    def readData(self):
        if self.reportDataFileList != None:
            return
        self.getAllFile()
        if len(self.reportDataFileList) == 0:
            raise ValueError('cuserr: Keine CSV-Datei zur Verarbeitung vorhanden.')
        isExist = os.path.exists(self.reportPath)
        if not isExist:
           os.makedirs(self.reportPath)   
        if self.saveCSV:
            isExist = os.path.exists(self.reportPath + 'prot/')
            if not isExist:
               os.makedirs(self.reportPath + 'prot/')         
        for filename in self.reportDataFileList:            
            print('sys: Verarbeitung von %s'%filename)
            try:
                with open(filename, 'r', encoding='utf8') as file:
                    Lines = file.readlines()
            except:
                raise ValueError('cuserr: Die gesendete Datei %s konnte nicht gelesen werden.'%filename) 

            self.kontoID = 1
            self._quellDatei = filename
            dt={}
            datalist = []
            data =  {}
            pattern = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$"
            dataname = None
            datatype = None
            year = None
            hcode = 0
            self.lastParseError = None
            for linecount, line in enumerate(Lines, start=1):
                raw_line = line.rstrip('\r\n')
                if not raw_line.strip():
                    continue
                for i in range(0,len(line)):
                    hcode += ord(line[i])
                line = line.strip()
                line = csvData.replace_german_umlaute(line)
                if linecount == 1:                   
                    if line == 'Statement,Header,Feldname,Feldwert':
                        datatype = 'ibb'
                    elif 'Datum;Typ;Wert;Buchungswaehrung;Bruttobetrag' in line:
                        datatype = 'ppKonto'
                        dateiname = filename[filename.rfind('/')+1:filename.rfind('.')]
                    else:
                        raise ValueError('cuserr: Die gesendete Datei %s entspricht in der ersten Zeile keinem bekannten Format.'%filename)
                if datatype == 'ibb':
                    
                    if line.find(' - Gehalten bei Interactive Brokers') > 0:
                        
                        line = line.replace(' - Gehalten bei Interactive Brokers (U.K.) Limited, gefuehrt von Interactive Brokers LLC','')
                        line = line.replace(' - Gehalten bei Interactive Brokers (U.K.) Limited','')
                    if line.find('"') >= 0:
                        linesp =  line.split('"')
                        newline = ''
                        for i in range(0,len(linesp)):
                            l = linesp[i]
                            if i % 2 > 0:                               
                                l = l.replace(', ',' ')
                                if l.find(',') >= 0:
                                    l = l.replace(',','')
                            newline += l
                        line = newline
                    items = line.split(',')
                    if len(items) < 2:
                        excerpt = raw_line.strip()[:80]
                        self.lastParseError = {
                            'filename': filename,
                            'line': linecount,
                            'excerpt': excerpt,
                            'parsed_line': line[:200],
                        }
                        raise ValueError(
                            'cuserr: Die gesendete Datei %s entspricht in Zeile %d '
                            'nicht dem notwendigen Format. Ausschnitt=%r'
                            % (os.path.basename(filename), linecount, excerpt)
                        )
                    
                    if items[1][:6] == 'Header' :
                        if len(data)>0:
                            self.storeData(data,dt,dataname)
                        data = {}
                        dataname = items[0]
                        
                        if dataname == 'Statement' and dataname in dt:
                            
                            self.prepareData(dt,hcode)
                            self.kontoID = 1
                            hcode=0
                            dt =  {}
                            year = None    
                        data['info_type'] = []
                        for i in range(2,len(items)):
                            if len(items[i]) == 0:
                                items[i] = 'd'+str(i)
                            data[items[i]] = []
                        data['Tid'] = []
                        datalist = list(data)
                        if dataname in DIVIDENDEN_SEKTIONEN and 'Beschreibung' in datalist:
                            data['_OriginalBeschreibung'] = []
                            beschreibung_index = datalist.index('Beschreibung') + 1
                    elif items[1] == 'Data' or items[1] == 'SubTotal' or items[1] == 'Total':
                        for i in range(0,len(datalist)-1):
                            if i+1 < len(items):
                                data[datalist[i]].append(items[i+1])
                            else:
                                data[datalist[i]].append('')
                        if '_OriginalBeschreibung' in data:
                            original = next(csv.reader([raw_line]))
                            data['_OriginalBeschreibung'].append(
                                original[beschreibung_index] if beschreibung_index < len(original) else '')
                        if dataname == 'Statement':
                            data['Tid'].append("T00{:05d}".format(self.tidcount))
                            self.tidcount += 1
                        elif dataname == 'Kontoinformation':
                            if items[2] == "Account":
                                self.kontoID = items[3]
                            data['Tid'].append("T00{:05d}".format(self.tidcount))
                            self.tidcount += 1
                        else:
                            if year == None:
                                
                                if 'Statement' in dt:
                                    year = self.getYear(dt['Statement'])
                                    if self.kontoID in self.ibb and year in self.ibb[self.kontoID] and self.kontoID == 1 and year == self.defaultyear:   
                                            raise ValueError('cuserr: Die gesendete Datei %s hat Termin-Ueberschneidungen. Bitte leite die csv-Dateien ueberschneidungsfrei aus. Vermeide die Ausleitung eines Jahres in mehreren Teilen und erstelle pro Kalenderjahr immer nur eine CSV-Datei. Oder wenn du verkettete Multikonten ausgeleitet hast, leite bitte ebenfalls die Kontoinformation fuer alle Dateien mit aus, um die Konteninhalte zuordnen zu koennen.'%filename)
                                else:
                                    raise ValueError('syserr: statement format')
                            data['Tid'].append("T{:02d}{:05d}".format(year%100,self.tidcount)) 
                            self.tidcount += 1
                elif datatype == 'ppKonto':
                    line = line.replace('"','')
                    items = line.split(';')
                    if linecount == 1:
                        for i in items:
                            data[i] = []
                        datalist = list(data)
                        dataname = dateiname
                    else:
                        is_valid_format = bool(re.match(pattern, items[0]))
                        if len(items) == len(datalist) and is_valid_format:
                            for i in range(0,len(datalist)):
                                data[datalist[i]].append(items[i])
                else:
                    raise ValueError('syserr: unknown csvtype %s' % csvtype)
            if len(data) == 0:
                raise ValueError(
                    'cuserr: Die gesendete Datei %s enthält keine interpretierbaren Daten.'
                    % os.path.basename(filename)
                )
            
            if datatype == 'ibb':
                self.storeData(data,dt,dataname)
                year = self.prepareData(dt,hcode)
                if year in self.dateibasis:
                    self.dateibasis[year].append(os.path.basename(filename))
                else:
                    self.dateibasis[year] = [os.path.basename(filename)]
                
                    
            elif datatype == 'ppKonto':
                self.ppKonto[dateiname] = pd.DataFrame(data)
                self.ppKonto[dateiname]['Datum'] = pd.to_datetime(self.ppKonto[dateiname]['Datum']).dt.date
                self.ppKonto[dateiname]['Wert'] = self.ppKonto[dateiname]['Wert'].str.replace('.','')
                self.ppKonto[dateiname]['Wert'] = self.ppKonto[dateiname]['Wert'].str.replace(',','.')
                if 'Waehrung Bruttobetrag' not in self.ppKonto[dateiname].columns:
                    self.ppKonto[dateiname]['Waehrung Bruttobetrag'] = ''
        self._doppeltePeriodenEntfernen()

    def getYear(self,pdStatement):
        months = {'Januar':1,'Februar':2,'M&auml;rz':3,'April':4,'Mai':5,'Juni':6,'Juli':7,'August':8,\
                  'September':9,'Oktober':10,'November':11,'Dezember':12}
        
        self.period = pdStatement.loc[pdStatement['Feldname'] == 'Period']['Feldwert'].values[0]
        if self.period.find('-') > 0:
            (start,end) = self.period.split('-')
            startyear = int(start.strip()[-4:])
            if startyear < 2010:
                raise ValueError('cuserr: Nicht unterst&uuml;tztes Jahr in CSV-Datei gefunden %d' % startyear)
            (ms,ts,ys) = start.strip().split(' ')
            if ms == 'Maerz':
                ms = 'M&auml;rz'
            startdt = date(int(ys), int(months[ms]), int(ts))
            start = f"{ts}. {ms} {ys}"
            (me,te,ye) = end.strip().split(' ')
            if me == 'Maerz':
                me = 'M&auml;rz'
            end = f"{te}. {me} {ye}"
            enddt = date(int(ye), int(months[me]), int(te))            
            endyear = int(end.strip()[-4:])
            if endyear > startyear:
                endp = f"31. Dezember {ys}"
                enddtp = date(int(ys), 12, 31)
                startp = f"1. Januar {ye}"
                startdtp = date(int(ye), 1, 1)
                self.yearinfo[startyear] = {'start':start, 'end':endp, 'startdt':startdt, 'enddt':enddtp}
                self.yearinfo[endyear] = {'start':startp, 'end':end, 'startdt':startdtp, 'enddt':enddt}
            else:
                self.yearinfo[startyear] = {'start':start, 'end':end, 'startdt':startdt, 'enddt':enddt}
            
            
            return startyear            
        else:
            raise ValueError('cuserr: Unzureichende Periode in CSV-Datei.')
            return 0
    
    def readAbr(self):
        if self.abr == None:
            print('sys: Lese Abkuerzungen')
            path = self.dataPath+'abr_code.csv'
            self.abr = pd.read_csv(path)
            path = self.dataPath+'abr_st.csv'
            self.st = pd.read_csv(path)
            path = self.dataPath+'abr_st2.csv'
            self.st2 = pd.read_csv(path)
            path = self.dataPath+'abr_st3.csv'
            self.st3 = pd.read_csv(path)



    def writeHTML_IBReport(self,name,sections,transactions):
        header = '''
<!DOCTYPE html>
<html lang='de'>
    <head>
        <link rel="stylesheet" href="https://maxcdn.bootstrapcdn.com/bootstrap/3.3.1/css/bootstrap.min.css">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>body{ margin:0 100; }</style>
    </head>
    <body>
        <div class="container-fluid">
            <div class="row">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                    <!-- *** Section 0 *** --->
                    <h3><strong>Finanz&uuml;bersicht zum IB Broker Finanzreport</strong></h3> '''
        sectionfin = '''                                            
                </div>
                <div class="col-md-1"></div>
            </div>'''
        java = '''
        <script id="t4rilink">const idcElement = document.getElementById('dynamic-link');if (idcElement) {const idcValue = idcElement.getAttribute('idc');const linkElements = document.querySelectorAll('a.dynamic-alink');
                linkElements.forEach(link => {link.href = "https://t4ri.de/?page_id=901&idc="+idcValue+"&pid="+link.dataset.pid;});}</script>'''
        footer = '''
            <div class="row">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                <h4><strong>Datenbasis</strong></h4>
                <p>Die Finanz&uuml;bersicht basiert auf den Daten:</p>
                <table><tr><th style="width:30%">Jahr</th><th>Dateiname</th></tr>'''
        if self.mainReport.multikonto:
            kontoname = f'{self.mainReport.aktivesKonto}_'
            for k in self.kontoIDs:
                account = str(k)
                if k == self.mainReport.aktivesKonto:
                    header += "<h4><strong>Bericht zum Konto "+account+"</strong></h4>"
                else:
                    header += '<p>Link zum Konto <a href="'+name+'1_'+account+'_'+self.timestamp+'.html" target="_blank" class="dynamic-alink" data-pid="K'+account+'">'+account+'</a></p>'
        else:
            kontoname = ""
        b = self.dateibasis
        for i in b:
            footer += "<tr><td>"+str(i)+"</td><td>"
            for fname in b[i]:
                footer += fname + "<br/>"
            footer += "</td></tr>\n"            
        footer += ''' 
                </table>
                </div>
                <div class="col-md-1"></div>
            </div>
            <div class="row">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                <p><br>Diese unverbindliche Finanz&uuml;bersicht wurde erstellt am '''+ datetime.today().strftime("%d.%m.%Y")+''' von <a href="https://t4ri.de">t4ri</a>, Version ''' + self.version +'''</p><br/>
                </div>
                <div class="col-md-1"></div>
            </div>
        </div>'''
        bodyfin = '</body></html>'      
        footer2 = '''
            <div class="row">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                <p><br>Diese unverbindliche Finanz&uuml;bersicht wurde erstellt am '''+ datetime.today().strftime("%d.%m.%Y")+''' von <a href="https://t4ri.de">t4ri</a>, Version ''' + self.version +'''</p><br/>
                </div>
                <div class="col-md-1"></div>
            </div>
        </div>        
    </body>
</html>'''        
        
        html_string = header + '<p>Berichtszeitraum ' + self.yearinfo[self.defaultyear]['start'] + ' - ' + self.yearinfo[self.defaultyear]['end'] + '</p>'
        if self.mainReport.aktivesKonto == self.kontoIDs[0]:
            for file in os.listdir(self.reportPath):
                if file.endswith('.html') and file.find('ueb') == 0:
                    os.remove(self.reportPath+file)
        sectionlist = {}
        sectionname = None
        headsize = 0
        for s in sections:
            (table,headline) = s
            if table != None:
                if transactions > self.splitbigdata:
                    if table == '<section>':
                        if sectionname != None: 
                            if len(html_string) > headsize:
                                sectionlist[sectionname] = html_string
                            html_string = header
                            html_string += '<h4><strong>Abschnitt <#####></strong></h4>'
                        sectionname = headline
                        headsize = len(html_string)
                if table != '<section>':                   
                    html_string += headline + "\n" + table + "<br/>\n"
        if sectionname != None and transactions > self.splitbigdata and len(html_string) > headsize:
            sectionlist[sectionname] = html_string
            
        if transactions <= self.splitbigdata:
            html_string += sectionfin
            html_string += footer + bodyfin
            path = self.reportPath+name+'1_'+kontoname+self.timestamp+'.html'
            file = open(path, 'w')        
            file.write(html_string)
            file.close()
        else:
            i = 1
            for s in sectionlist:
                html = sectionlist[s]
                if i == 1:
                    html += sectionfin
                    html += '''
                    <div class="row">
                        <div class="col-md-1"></div>
                        <div class="col-md-6">
                            <!-- *** Section 0 *** --->
                            <p>Auf Grund des Umfangs ist die Finanz&uuml;bersicht in mehrere Teile aufgeteilt.</p>
                            <h3><strong>Teilberichte</strong></h3> '''
                    j = 1
                    for sname in sectionlist:                        
                        if sname != s:
                            
                            html += str(j)+' - <a href="'+name+str(j)+'_'+kontoname+self.timestamp+'.html" target="_blank" class="dynamic-alink" data-pid="'+str(j+10)+'">'+sname+"</a><br>\n"
                        else:
                            html += str(j)+' - '+sname+" (dieser Bericht)<br>\n"
                        j += 1
                    html += '<br>'
                    html += sectionfin
                    html += footer + java + bodyfin
                else:
                    rep = str(i) + " von " + str(len(sectionlist))
                    html = html.replace('<#####>',rep)
                    html += sectionfin
                    html += footer2
                path = self.reportPath+name+str(i)+'_'+kontoname+self.timestamp+'.html'
                file = open(path, 'w')        
                file.write(html)
                file.close()
                i += 1


    def writeHTML_ppReport(self,name,sections):
        html_string = '''
<!DOCTYPE html>
<html lang='de'>
    <head>
        <link rel="stylesheet" href="https://maxcdn.bootstrapcdn.com/bootstrap/3.3.1/css/bootstrap.min.css">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>body{ margin:0 100; }</style>
    </head>
    <body>
        <div class="container-fluid">
            <div class="row">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                    <!-- *** Section 0 *** --->
                    <h3><strong>Portfolio Performance &Uuml;bersicht zum IB Broker Finanzreport</strong></h3>
                    <p>Berichtszeitraum ''' + self.yearinfo[self.defaultyear]['start'] + ' - ' + self.yearinfo[self.defaultyear]['end'] + '</p>'
        if self.mainReport.multikonto:
            kontoname = f'{self.mainReport.aktivesKonto}_'
            for k in self.kontoIDs:
                account = str(k)
                if k == self.mainReport.aktivesKonto:
                    html_string += "<h4><strong>Bericht zum Konto "+account+"</strong></h4>"
                else:
                    html_string += '<p>Link zum Konto <a href="'+name+'_'+account+'_'+self.timestamp+'.html" target="_blank" class="dynamic-alink" data-pid="K'+account+'">'+account+'</a></p>'
        else:
            kontoname = ""
        for s in sections:
            (table,headline) = s
            if table != None:
                html_string += headline + "\n" + table + "<br/>\n"
        html_string += '''
                </div>
                <div class="col-md-1"></div>
            </div>
        </div>

    </body>
</html>'''

        path = self.reportPath+name+"_"+kontoname+self.timestamp+'.html'
        file = open(path, 'w')        
        file.write(html_string)
        file.close()
        return html_string

    def writeHTML_StatReport(self,name,sections):
        html_string = '''
<!DOCTYPE html>
<html lang='de'>
    <head>
        <link rel="stylesheet" href="https://maxcdn.bootstrapcdn.com/bootstrap/3.3.1/css/bootstrap.min.css">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>body{ margin:0 100; }</style>
    </head>
    <body>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
                div.row { background-color: rgba(255, 255, 255, 0.9); }
                
                div.header { background-color: transparent; }

                .parallax {
                	background-image: url("https://t4ri.de/wp-content/uploads/2024/12/B1202411o.png");
                    min-height: 30vh; 
                	background-position: center;
                	background-repeat: no-repeat;
                	background-size: cover;
                }

                section.parallax {
                	background-image: url("https://t4ri.de/wp-content/uploads/2024/12/B1202411m.png");
                    min-height: 10vh; 
                }
                                
                /* Create the parallax scrolling effect */
                @media (prefers-reduced-motion: no-preference) {
                	.parallax { background-attachment: fixed; }
                }        
        </style>
        <div class="container-fluid">
           <header class="parallax">
           <div class="row header">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                <h2><br><br><strong>Statistik Report</strong></h2>
'''
        if self.mainReport.multikonto:
            kontoname = f'{self.mainReport.aktivesKonto}_'
            for k in self.kontoIDs:
                account = str(k)
                if k == self.mainReport.aktivesKonto:
                    html_string += "<h4><strong>Bericht zum Konto "+account+"</strong></h4>"
                else:
                    html_string += '<p>Link zum Konto <a href="'+name+'_'+account+'_'+self.timestamp+'.html" target="_blank" class="dynamic-alink" data-pid="K'+account+'">'+account+'</a></p>'
        else:
            kontoname = ""
        html_string += '<h4>Berichtszeitraum ' + self.yearinfo[self.defaultyear]['start'] + ' - ' + self.yearinfo[self.defaultyear]['end'] + '</h4></div><div class="col-md-1"></div></div></header><section class="parallax"></section>'
        lasthead = None
        for s in sections:
                if len(s) == 3:
                    (head,left,right) = s 
                    ikon = ''
                    print('sysinfo: wrong section in',head)
                else:
                    (ikon,head,left,right) = s    
                if len(head)>0 and lasthead != None:
                    html_string += '<div class="row"><div class="col-md-1"></div><div class="col-md-6">&nbsp;</div><div class="col-md-1"></div></div></section>'
                    html_string += '<section class="parallax"></section>'
                lasthead = head
                html_string += '<section class="parallax">'
                if len(head)>0:
                    html_string += '<div class="row"><div class="col-md-1"></div>'
                    if ikon != None:
                        html_string += '<div class="col-md-1" style="width:100px;"></div>'
                    html_string += '<div class="col-md-6"><h3>'+head+'</h3></div>'
                    html_string += '<div class="col-md-1"></div>'
                    if ikon == None:
                        html_string += '<div class="col-md-1"></div>'
                    html_string += '</div>'
                html_string += '<div class="row"><div class="col-md-1"></div>'
                if ikon != None:
                    html_string += '<div class="col-md-1" style="width:100px;"><font size="7" color="DarkBlue">'+ikon+'</font></div>'
                if len(right) > 0:
                    html_string += '<div class="col-md-2" style="width:400px;">' + left + '</div>'
                    html_string += '<div class="col-md-1" style="width:20px;"></div>'
                    html_string += '<div class="col-md-2" style="width:400px;">' + right + '</div>'
                else:
                    html_string += '<div class="col-md-6">' + left + '</div>'                    
                if ikon == None:
                    html_string += '<div class="col-md-1" style="width:100px;"></div>'
                html_string += '<div class="col-md-1"></div></div>'
  
        if lasthead != None:
            html_string += '<div class="row"><div class="col-md-1"></div><div class="col-md-6">&nbsp;</div><div class="col-md-1"></div></div></section>'
            html_string += '<section class="parallax"></section>'
        html_string += '''   
            <section>
            <div class="row">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                <h3>Datenbasis</h3>
                <p>Der Statistik Report basiert auf den Daten:</p>
                <table><tr><th style="width:30%">Jahr</th><th>Dateiname</th></tr>'''
        b = self.dateibasis
        for i in b:
            html_string += "<tr><td>"+str(i)+"</td><td>"
            for fname in b[i]:
                html_string += fname + "<br/>"
            html_string += "</td></tr>\n"            
        html_string += ''' 
                </table>
                </div>
                <div class="col-md-1"></div>
            </div>
            <div class="row">
                <div class="col-md-1"></div>
                <div class="col-md-6">
                <p><br>Der unverbindliche Report wurde erstellt am '''+ datetime.today().strftime("%d.%m.%Y")+''' von <a href="https://t4ri.de">t4ri</a>, Version ''' + self.version +'''</p><br/><br>
                </div>
                <div class="col-md-1"></div>
            </div>
            </section>
        </div>        
    </body>
</html>'''
        path = self.reportPath+name+'_'+kontoname+self.timestamp+'.html'
        file = open(path, 'w')        
        file.write(html_string)
        file.close()
        return html_string
