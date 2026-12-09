import pandas as pd
import numpy as np
import yfinance as yf
import json
import os
import re
import io
import time
import urllib
import urllib.request
import logging
from datetime import date, datetime, timedelta
from io import StringIO
from glob import glob
from curl_cffi import requests


class splits():
    datapath = "./data/"
    datafilelocal = datapath+"splits.csv"
    datafileoverride = datapath+"splits_override.csv"
    deutsche_boerse_instruments_url = "https://www.cashmarket.deutsche-boerse.com/dynamic/action/cash-de/Handel/Handelbare-Werte-Xetra/4410478/search"
    nasdaq_symbol_urls = [
        "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt",
        "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"
    ]
    nasdaq_splits_files = [
        datapath+"nasdaq_daily_list*.csv",
        datapath+"nasdaq_daily_list*.txt",
        datapath+"nasdaq_corporate_actions*.csv",
        datapath+"nasdaq_corporate_actions*.txt"
    ]
    lastupdate = None
    pdlocal = None
    saveData = False
    count = 0
    lastread = None
    request_limit = 20
    request_window_seconds = 10.0
    nasdaq_symbol_data = {}
    deutsche_boerse_instruments = None
    override_splits = None
    nasdaq_splits_data = None
    logger = logging.getLogger('yfinance')
    logger.disabled = True
    logger.propagate = False

    def _securityTypeFromText(value):
        if value == None:
            return None
        value = str(value).upper()
        if value in ["ETF", "ETFS", "ACTIVE ETFS", "EXCHANGE TRADED FUNDS"]:
            return "ETF"
        if value in ["EQUITY", "AKTIEN", "CS", "COMMON STOCK"]:
            return "Aktie"
        return None

    def _mergeSecurityType(current, candidate):
        if candidate not in ["Aktie", "ETF"]:
            return current
        if current == "ETF":
            return current
        if candidate == "ETF":
            return candidate
        if current not in ["Aktie", "ETF"]:
            return candidate
        return current

    def _symbolCandidates(symbol):
        candidates = set()
        if pd.isna(symbol):
            return candidates
        s = str(symbol).strip()
        if len(s) == 0:
            return candidates
        if s[-1] == 'd':
            s = s[:-1]
        for c in [s, s.replace(' ', '-'), s.replace(' ', '.'), s.replace('-', '.'), s.replace('.', '-')]:
            if len(c) > 0:
                candidates.add(c.upper())
        return candidates

    def _emptySplitResult(source='none',status='not_found'):
        return ({},source,status)

    def _parseSplitRatio(value):
        if value == None or pd.isna(value):
            return None
        value = str(value).strip()
        if len(value) == 0:
            return None
        numbers = {
            'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5',
            'six': '6', 'seven': '7', 'eight': '8', 'nine': '9', 'ten': '10',
            'eleven': '11', 'twelve': '12', 'thirteen': '13', 'fourteen': '14',
            'fifteen': '15', 'twenty': '20', 'twenty five': '25', 'fifty': '50'
        }
        normalized = value.lower().replace('-', ' ')
        for word in sorted(numbers, key=len, reverse=True):
            normalized = re.sub(r'\b'+re.escape(word)+r'\b', numbers[word], normalized)
        try:
            return float(value)
        except:
            pass
        m = re.search(r'(\d+(?:[.,]\d+)?)\s*(?:[:/\-]|for)\s*(\d+(?:[.,]\d+)?)', normalized, re.IGNORECASE)
        if m == None:
            return None
        a = float(m.group(1).replace(',','.'))
        b = float(m.group(2).replace(',','.'))
        if b == 0:
            return None
        return a / b

    def _parseSplitDate(value):
        if value == None or pd.isna(value):
            return None
        if hasattr(value,'date'):
            return value.date()
        for fmt in ['%Y-%m-%d','%d.%m.%Y','%m/%d/%Y','%Y%m%d']:
            try:
                return datetime.strptime(str(value).strip(),fmt).date()
            except:
                pass
        try:
            return pd.to_datetime(value).date()
        except:
            return None

    def _serializeSplits(sp):
        return json.dumps({d.strftime("%Y-%m-%d") if hasattr(d,'strftime') else str(d): sp[d] for d in sp})

    def _deserializeSplits(value):
        if value == None or pd.isna(value):
            return {}
        if isinstance(value,dict):
            return value
        value = str(value).strip()
        if len(value) == 0 or value == '{}':
            return {}
        try:
            raw = json.loads(value)
            return {datetime.strptime(str(d), "%Y-%m-%d").date(): float(raw[d]) for d in raw}
        except:
            pass
        res = {}
        s = value.replace("{", "").replace("}", "").split(",")
        for item in s:
            if item.find(":") < 0:
                continue
            parts = item.split(":")
            try:
                sd = datetime.strptime(parts[0].strip().strip('"'), "%Y-%m-%d").date()
                res[sd] = float(parts[1].strip())
            except:
                pass
        return res

    def _mergeSplits(*sources):
        merged = {}
        used = []
        for sp,source,status in sources:
            if len(sp) == 0:
                continue
            merged.update(sp)
            used.append(source)
        if len(merged) == 0:
            return splits._emptySplitResult()
        return (merged,'+'.join(used),'ok')

    def _readUrl(url):
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as http_response:
            return http_response.read().decode('utf-8', errors='ignore')

    def _lookupNasdaqTrader(symbol):
        candidates = splits._symbolCandidates(symbol)
        if len(candidates) == 0:
            return (None,'')
        for url in splits.nasdaq_symbol_urls:
            try:
                if url not in splits.nasdaq_symbol_data:
                    splits._limitExternalLookup()
                    body = splits._readUrl(url)
                    splits.nasdaq_symbol_data[url] = pd.read_csv(StringIO(body), sep='|')
                df = splits.nasdaq_symbol_data[url]
            except Exception as e:
                print('sys: split read error nasdaqtrader',symbol,e)
                continue
            df = df[~df.iloc[:,0].astype(str).str.startswith('File Creation Time')]
            symbol_col = None
            for col in ['Symbol', 'ACT Symbol', 'NASDAQ Symbol']:
                if col in df.columns:
                    symbol_col = col
                    break
            if symbol_col == None or 'ETF' not in df.columns:
                continue
            hits = df[df[symbol_col].astype(str).str.upper().isin(candidates)]
            if hits.empty and 'NASDAQ Symbol' in df.columns:
                hits = df[df['NASDAQ Symbol'].astype(str).str.upper().isin(candidates)]
            if hits.empty:
                continue
            row = hits.iloc[0]
            security_type = "ETF" if str(row['ETF']).upper() == "Y" else "Aktie"
            name = ''
            for col in ['Security Name', 'Company issuing the security']:
                if col in hits.columns:
                    name = str(row[col])
                    break
            return (security_type,name)
        return (None,'')

    def _lookupOverrideSplits(symbol):
        candidates = splits._symbolCandidates(symbol)
        if len(candidates) == 0:
            return splits._emptySplitResult('override')
        if splits.override_splits is None:
            if os.path.exists(splits.datafileoverride):
                splits.override_splits = pd.read_csv(splits.datafileoverride, dtype=str)
            else:
                splits.override_splits = pd.DataFrame()
        if splits.override_splits.empty:
            return splits._emptySplitResult('override')
        columns = {str(c).strip().lower(): c for c in splits.override_splits.columns}
        symbol_col = columns.get('symbol')
        date_col = columns.get('date') or columns.get('datum') or columns.get('ex-date') or columns.get('exdate')
        ratio_col = columns.get('ratio') or columns.get('split') or columns.get('factor') or columns.get('faktor')
        if symbol_col == None or date_col == None or ratio_col == None:
            return splits._emptySplitResult('override','invalid_format')
        hits = splits.override_splits[splits.override_splits[symbol_col].astype(str).str.upper().isin(candidates)]
        sp = {}
        for _, row in hits.iterrows():
            split_date = splits._parseSplitDate(row[date_col])
            ratio = splits._parseSplitRatio(row[ratio_col])
            if split_date != None and ratio != None:
                sp[split_date] = ratio
        if len(sp) == 0:
            return splits._emptySplitResult('override')
        return (sp,'override','ok')

    def _readNasdaqSplitsFiles():
        if splits.nasdaq_splits_data is not None:
            return splits.nasdaq_splits_data
        dfs = []
        for pattern in splits.nasdaq_splits_files:
            for fpath in glob(pattern):
                try:
                    dfs.append(pd.read_csv(fpath, sep=None, engine='python', dtype=str))
                except Exception as e:
                    print('sys: split read error nasdaq daily list',fpath,e)
        if len(dfs) == 0:
            splits.nasdaq_splits_data = pd.DataFrame()
        else:
            splits.nasdaq_splits_data = pd.concat(dfs, ignore_index=True)
        return splits.nasdaq_splits_data

    def _lookupNasdaqTraderSplits(symbol):
        candidates = splits._symbolCandidates(symbol)
        if len(candidates) == 0:
            return splits._emptySplitResult('nasdaqtrader')
        df = splits._readNasdaqSplitsFiles()
        if df.empty:
            return splits._emptySplitResult('nasdaqtrader','no_file')
        columns = {str(c).strip().lower(): c for c in df.columns}
        symbol_col = columns.get('symbol') or columns.get('security symbol') or columns.get('issue symbol') or columns.get('new symbol')
        date_col = columns.get('ex-date') or columns.get('ex date') or columns.get('effective date') or columns.get('marketplace effective date') or columns.get('date')
        ratio_col = columns.get('stock split ratio') or columns.get('split ratio') or columns.get('ratio') or columns.get('split') or columns.get('distribution amount')
        action_col = columns.get('action') or columns.get('event type') or columns.get('corporate action type') or columns.get('dividend type') or columns.get('description')
        if symbol_col == None or date_col == None or ratio_col == None:
            return splits._emptySplitResult('nasdaqtrader','invalid_format')
        hits = df[df[symbol_col].astype(str).str.upper().isin(candidates)]
        if action_col != None and not hits.empty:
            action = hits[action_col].astype(str).str.lower()
            hits = hits[action.str.contains('split|stock dividend|reverse', regex=True, na=False)]
        sp = {}
        for _, row in hits.iterrows():
            split_date = splits._parseSplitDate(row[date_col])
            ratio = splits._parseSplitRatio(row[ratio_col])
            if split_date != None and ratio != None:
                sp[split_date] = ratio
        if len(sp) == 0:
            return splits._emptySplitResult('nasdaqtrader')
        return (sp,'nasdaqtrader','ok')

    def _lookupYfinanceSplits(stock):
        try:
            splits._limitExternalLookup()
            stocksplits = stock.get_splits()
        except:
            return splits._emptySplitResult('yfinance','error')
        if stocksplits is None:
            return splits._emptySplitResult('yfinance','not_found')
        if hasattr(stocksplits,'to_dict'):
            stocksplits = stocksplits.to_dict()
        if stocksplits is None:
            return splits._emptySplitResult('yfinance','not_found')
        sp = {}
        date_start = datetime.strptime('01-01-2020', '%d-%m-%Y').date()
        for s in stocksplits:
            split_date = s.date() if hasattr(s,'date') else splits._parseSplitDate(s)
            if split_date != None and split_date >= date_start:
                sp[split_date] = stocksplits[s]
        if len(sp) == 0:
            return splits._emptySplitResult('yfinance')
        return (sp,'yfinance','ok')

    def lookupSplits(symbol,stock=None):
        override = splits._lookupOverrideSplits(symbol)
        if len(override[0]) > 0:
            return override
        yfsplits = splits._emptySplitResult('yfinance','skipped')
        if stock != None:
            yfsplits = splits._lookupYfinanceSplits(stock)
        nasdaq = splits._lookupNasdaqTraderSplits(symbol)
        return splits._mergeSplits(yfsplits,nasdaq)

    def _lookupDeutscheBoerse(symbol):
        if splits.deutsche_boerse_instruments is False:
            return (None,'')
        candidates = splits._symbolCandidates(symbol)
        if len(candidates) == 0:
            return (None,'')
        try:
            if splits.deutsche_boerse_instruments is None:
                splits._limitExternalLookup()
                body = splits._readUrl(splits.deutsche_boerse_instruments_url)
                m = re.search(r'https://www\.cashmarket\.deutsche-boerse\.com/resource/blob/[^"\']+/data/t7-xetr-allTradableInstruments\.csv', body)
                if m == None:
                    m = re.search(r'/resource/blob/[^"\']+/data/t7-xetr-allTradableInstruments\.csv', body)
                if m == None:
                    return (None,'')
                url = m.group(0)
                if url.startswith('/'):
                    url = 'https://www.cashmarket.deutsche-boerse.com' + url
                splits._limitExternalLookup()
                body = splits._readUrl(url)
                splits.deutsche_boerse_instruments = pd.read_csv(StringIO(body), sep=';', skiprows=2, dtype=str)
            df = splits.deutsche_boerse_instruments
        except Exception as e:
            print('sys: split read error deutsche boerse',symbol,e)
            splits.deutsche_boerse_instruments = False
            return (None,'')
        columns = {str(c).strip().lower(): c for c in df.columns}
        symbol_col = columns.get('kürzel') or columns.get('kuerzel') or columns.get('symbol') or columns.get('mnemonic') or columns.get('instrument mnemonic')
        type_col = columns.get('art') or columns.get('type') or columns.get('instrument type')
        name_col = columns.get('titel') or columns.get('title') or columns.get('name') or columns.get('instrument')
        if symbol_col == None or type_col == None:
            return (None,'')
        hits = df[df[symbol_col].astype(str).str.upper().isin(candidates)]
        if hits.empty:
            return (None,'')
        row = hits.iloc[0]
        security_type = splits._securityTypeFromText(row[type_col])
        name = '' if name_col == None else str(row[name_col])
        return (security_type,name)

    def _lookupDeutscheBoerseReference(symbol):
        if splits.deutsche_boerse_instruments is False:
            return {}
        candidates = splits._symbolCandidates(symbol)
        if len(candidates) == 0:
            return {}
        (security_type,name) = splits._lookupDeutscheBoerse(symbol)
        if splits.deutsche_boerse_instruments is None or splits.deutsche_boerse_instruments is False:
            return {}
        df = splits.deutsche_boerse_instruments
        columns = {str(c).strip().lower(): c for c in df.columns}
        symbol_col = columns.get('kürzel') or columns.get('kuerzel') or columns.get('symbol') or columns.get('mnemonic') or columns.get('instrument mnemonic')
        isin_col = columns.get('isin')
        wkn_col = columns.get('wkn')
        if symbol_col == None:
            return {}
        hits = df[df[symbol_col].astype(str).str.upper().isin(candidates)]
        if hits.empty:
            return {}
        row = hits.iloc[0]
        return {
            'Type': security_type,
            'Name': name,
            'ISIN': '' if isin_col == None or pd.isna(row[isin_col]) else str(row[isin_col]),
            'WKN': '' if wkn_col == None or pd.isna(row[wkn_col]) else str(row[wkn_col])
        }

    def lookupSecurityType(symbol):
        security_type = None
        name = ''
        for lookup in [splits._lookupNasdaqTrader, splits._lookupDeutscheBoerse]:
            (candidate_type,candidate_name) = lookup(symbol)
            security_type = splits._mergeSecurityType(security_type,candidate_type)
            if name == '' and candidate_name != '':
                name = candidate_name
        return (security_type,name)

    def _ensureColumns():
        if splits.pdlocal is None:
            return
        defaults = {
            'Symbol': '',
            'Name': '',
            'Splits': '{}',
            'Info': 0,
            'update': date.today(),
            'Type': '-',
            'SplitSource': '',
            'SplitStatus': '',
            'TypeSource': '',
            'LastCheck': '',
            'ISIN': '',
            'WKN': ''
        }
        for col in defaults:
            if col not in splits.pdlocal.columns:
                splits.pdlocal[col] = defaults[col]

    def _limitExternalLookup():
        now = time.monotonic()
        if splits.lastread is None or now - splits.lastread >= splits.request_window_seconds:
            splits.lastread = now
            splits.count = 0
        if splits.count >= splits.request_limit:
            wait = max(0.0, splits.request_window_seconds - (now - splits.lastread))
            if wait > 0:
                print('sys: split count limit exceeded')
                try:
                    time.sleep(wait)
                except Exception:
                    pass
            splits.lastread = time.monotonic()
            splits.count = 0
        splits.count += 1

    def _setReferenceData(index,symbol):
        ref = splits._lookupDeutscheBoerseReference(symbol)
        changed = 0
        for col in ['ISIN','WKN']:
            if col in ref and ref[col] != '' and (pd.isna(splits.pdlocal.at[index,col]) or str(splits.pdlocal.at[index,col]) == ''):
                splits.pdlocal.at[index,col] = ref[col]
                changed += 1
        if 'Name' in ref and ref['Name'] != '' and (pd.isna(splits.pdlocal.at[index,'Name']) or str(splits.pdlocal.at[index,'Name']) == ''):
            splits.pdlocal.at[index,'Name'] = ref['Name']
            changed += 1
        return changed

    def maintenanceSecurityTypes():
        splits.readSplits()
        if splits.pdlocal is None or splits.pdlocal.empty:
            print('sys: maintenance splits keine Daten')
            return 0
        splits._ensureColumns()
        changed = 0
        reference_changed = 0
        type_changed = 0
        split_changed = 0
        for i in splits.pdlocal.index:
            symbol = splits.pdlocal.at[i,'Symbol']
            if len(splits._symbolCandidates(symbol)) == 0:
                print('sys: maintenance splits symbol leer',i)
                continue
            ref_changed = splits._setReferenceData(i,symbol)
            reference_changed += ref_changed
            changed += ref_changed
            (security_type,security_name) = splits.lookupSecurityType(symbol)
            if security_type in ["Aktie", "ETF"] and splits.pdlocal.at[i,'Type'] != security_type:
                print('sys: maintenance splits type',symbol,splits.pdlocal.at[i,'Type'],'->',security_type)
                splits.pdlocal.at[i,'Type'] = security_type
                splits.pdlocal.at[i,'TypeSource'] = 'market'
                splits.pdlocal.at[i,'update'] = date.today()
                type_changed += 1
                changed += 1
            if security_name != '' and (pd.isna(splits.pdlocal.at[i,'Name']) or str(splits.pdlocal.at[i,'Name']) == ''):
                splits.pdlocal.at[i,'Name'] = security_name
                splits.pdlocal.at[i,'update'] = date.today()
                reference_changed += 1
                changed += 1
            old_splits = splits._deserializeSplits(splits.pdlocal.at[i,'Splits'])
            (sp,source,status) = splits.lookupSplits(symbol)
            if len(sp) > 0 and sp != old_splits:
                print('sys: maintenance splits split',symbol,source)
                splits.pdlocal.at[i,'Splits'] = splits._serializeSplits(sp)
                splits.pdlocal.at[i,'Info'] = 2
                splits.pdlocal.at[i,'SplitSource'] = source
                splits.pdlocal.at[i,'SplitStatus'] = status
                splits.pdlocal.at[i,'update'] = date.today()
                split_changed += 1
                changed += 1
            elif status != 'skipped':
                splits.pdlocal.at[i,'SplitStatus'] = status
            splits.pdlocal.at[i,'LastCheck'] = date.today().isoformat()
        if changed > 0:
            splits.saveData = True
            splits.save()
        print('sys: maintenance type',type_changed,'Anpassungen')
        print('sys: maintenance reference',reference_changed,'Anpassungen')
        print('sys: maintenance splits',split_changed,'neue/geaenderte Splits')
        print('sys: maintenance total',changed,'Anpassungen')
        return changed

    def readSymbol(symbol,precheck=True):
        
        if pd.isna(symbol):
            return (False,None)
        symbol = str(symbol).strip()
        if len(symbol) == 0:
            return (False,None)
        if symbol[-1] == 'd':
            s = symbol[:-1]+'.DE'
            precheck = False
        else:
            s = symbol  
        if s.find(' ') > 0:
            s = s.replace(' ','-')

        found = True
        info = 0
        
        '''
        if precheck:
            req_url = 'https://finance.yahoo.com/quote/'+s
            splits.lastread = datetime.now()
            try:
                http_response = urllib.request.urlopen(req_url)
                body = str(http_response.read())
            except Exception as e:
                print('sys: split read error yahoo',s,e)
                if str(e).find('404') >= 0:
                    info = -1
                found = False
            if found:
                found = body.find('No results for ') < 0
                if not found:
                    info = -1
        '''
        found = True
        if found:
            try:
                session = requests.Session(impersonate="chrome")
                stock = yf.Ticker(s, session=session)
                splits._limitExternalLookup()
                stock_info = stock.info
                stockname = stock_info['shortName']
                quotetype = splits._securityTypeFromText(stock_info['quoteType'])
            except Exception:
                print('sys: split read error yfinance',s)
                found = False
                info = -1
            if found:
                (stocksplits,split_source,split_status) = splits.lookupSplits(symbol,stock)
        (market_type,market_name) = splits.lookupSecurityType(symbol)
        if market_type != None:
            quotetype = splits._mergeSecurityType(quotetype if found else None,market_type)
            if not found:
                found = True
                info = 0
                stockname = market_name
                stocksplits = {}
                (stocksplits,split_source,split_status) = splits.lookupSplits(symbol)
            elif stockname == '' and market_name != '':
                stockname = market_name

        if not found:
            new_row = {'Symbol': [symbol], 'Name': [''], 'Splits': [{}], 'Type': ['-'], 'Info':[info], 'update' : [date.today()],
                       'SplitSource':[''], 'SplitStatus':['not_found'], 'TypeSource':[''], 'LastCheck':[date.today().isoformat()], 'ISIN':[''], 'WKN':['']  }
        else:
            sp = splits._serializeSplits(stocksplits)
            info = 1
            if len(stocksplits)>0:
                info = 2
            if quotetype == None:
                quotetype = '-'
            ref = splits._lookupDeutscheBoerseReference(symbol)
            isin = ref.get('ISIN','')
            wkn = ref.get('WKN','')
            if stockname == '' and ref.get('Name','') != '':
                stockname = ref['Name']
            if quotetype == '-' and ref.get('Type',None) != None:
                quotetype = ref['Type']
            type_source = 'deutsche-boerse' if ref.get('Type',None) != None else ('market' if market_type != None else 'yfinance')
            new_row = {'Symbol': [symbol], 'Name': [stockname], 'Splits': [sp], 'Type': [quotetype], 'Info':[info], 'update' : [date.today()],
                       'SplitSource':[split_source], 'SplitStatus':[split_status], 'TypeSource':[type_source],
                       'LastCheck':[date.today().isoformat()], 'ISIN':[isin], 'WKN':[wkn]}
            
        return (found,new_row)

    def newSymbol(symbol):
        print('sys: neues Symbol',symbol)
        (found,new_row) = splits.readSymbol(symbol)
        if new_row != None:
            if splits.lastupdate == None:
                
                splits.pdlocal = pd.DataFrame(new_row)
                splits.lastupdate = date.today()
            else:
                df = pd.DataFrame(new_row)
                splits.pdlocal = pd.concat([splits.pdlocal,df], ignore_index=True)
            
            splits.saveData = True

    def save():
        if splits.saveData:
            try:
                directory = os.path.dirname(splits.datafilelocal)
                if len(directory) > 0:
                    os.makedirs(directory, exist_ok=True)
                splits.pdlocal = splits.pdlocal.sort_values(by=['Symbol'])
                splits.pdlocal.to_csv(splits.datafilelocal,index=False)
                splits.saveData = False
            except Exception:
                print('sys: split cache save error')

    def updateSymbol(symbol):
        
        splits._ensureColumns()
        i = splits.pdlocal.index[splits.pdlocal['Symbol'] == symbol][0]
        preCheck = splits.pdlocal.loc[i]['Info'] <= 0
        (found,new_row) = splits.readSymbol(symbol,preCheck)
        if found and new_row['Info'][0] >= splits.pdlocal.loc[i]['Info']:
            splits.pdlocal.at[i,'Splits'] = new_row['Splits'][0]
            splits.pdlocal.at[i,'update'] = new_row['update'][0]
            splits.pdlocal.at[i,'Info'] = new_row['Info'][0]
            splits.pdlocal.at[i,'SplitSource'] = new_row['SplitSource'][0]
            splits.pdlocal.at[i,'SplitStatus'] = new_row['SplitStatus'][0]
            splits.pdlocal.at[i,'LastCheck'] = new_row['LastCheck'][0]
            if new_row['Info'][0] == 2:
                splits.pdlocal.at[i,'Name'] = new_row['Name'][0]
            splits.saveData = True
        elif not found and new_row['Info'][0] == -1:
            splits.pdlocal.at[i,'update'] = new_row['update'][0]
            
            
            cached_splits = splits._deserializeSplits(
                splits.pdlocal.at[i,'Splits'])
            if len(cached_splits) == 0:
                splits.pdlocal.at[i,'Info'] = new_row['Info'][0]
            splits.pdlocal.at[i,'LastCheck'] = new_row['LastCheck'][0]
            splits.saveData = True
        t = splits.pdlocal.loc[i]
        if found and new_row['Type'][0] != splits.pdlocal.at[i,'Type']:
            splits.pdlocal.at[i,'Type'] = new_row['Type'][0]
            splits.pdlocal.at[i,'TypeSource'] = new_row['TypeSource'][0]
            splits.pdlocal.at[i,'update'] = new_row['update'][0]
            
            splits.saveData = True
        for col in ['ISIN','WKN']:
            if new_row[col][0] != '' and (pd.isna(splits.pdlocal.at[i,col]) or str(splits.pdlocal.at[i,col]) == ''):
                splits.pdlocal.at[i,col] = new_row[col][0]
                splits.saveData = True

    def isValidSymbol(symbol):
        i = splits.pdlocal.index[splits.pdlocal['Symbol'] == symbol][0]
        return splits.pdlocal.loc[i]['Info'] > 0
            
    def getSplit(symbol,datum,lastdate,option=False):
        splits.readSplits()
        
        newSym = False
        if  splits.lastupdate == None or symbol not in splits.pdlocal['Symbol'].to_list():
            if option:
                s = symbol + 'd'
                if s not in splits.pdlocal['Symbol'].to_list():                    
                    newSym = True
                symbol = s
            else:
                newSym = True
        if newSym:
            splits.newSymbol(symbol)
        il = splits.pdlocal.index[splits.pdlocal['Symbol'] == symbol]
        if len(il) == 0:
            raise ValueError('syserr: split symbol error '+symbol)
        i = il[0]
        data = splits.pdlocal.loc[i].to_dict()   
        if  data['Info'] >= 0 and (date.today() - data['update'])/timedelta(days=1) > 90:
            splits.updateSymbol(symbol)
            i = splits.pdlocal.index[splits.pdlocal['Symbol'] == symbol][0]
            data = splits.pdlocal.loc[i].to_dict()            
        res = splits._deserializeSplits(data['Splits'])
        
        
        if data['Info'] < 2 and len(res) == 0:
            return None
        ret = {}
        for s in res:
            sd = s if hasattr(s,'year') else datetime.strptime(str(s).strip('"'), "%Y-%m-%d").date()
            if sd >= datum and sd <= lastdate:
                ret[sd] = res[s]
        if len(ret)>0:
            return ret            
        return None

    def getSymbolName(symbol):
        splits.readSplits()
        s = symbol     
        if  symbol not in splits.pdlocal['Symbol'].to_list():
            symbol = symbol + 'd'
            if  symbol not in splits.pdlocal['Symbol'].to_list():
                return (symbol,False)
            if symbol[-1] == 'd':
                s = symbol[:-1]+'.DE'    
            else:
                s = symbol  
        i = splits.pdlocal.index[splits.pdlocal['Symbol'] == symbol][0]
        data = splits.pdlocal.loc[i].to_dict()            
        return (s,data['Info']>0)
         
    def getType(symbol):
        splits.readSplits()
        s = symbol     
        if  symbol not in splits.pdlocal['Symbol'].to_list():
            symbol = symbol + 'd'
            if  symbol not in splits.pdlocal['Symbol'].to_list():
                return None
            if symbol[-1] == 'd':
                s = symbol[:-1]+'.DE'    
            else:
                s = symbol  
        i = splits.pdlocal.index[splits.pdlocal['Symbol'] == symbol][0]
        data = splits.pdlocal.loc[i].to_dict()  
        if data['Type'] != "Aktie" and data['Type'] != "ETF" and data['Type'] != '-':
            splits.updateSymbol(symbol)
            data = splits.pdlocal.loc[i].to_dict()
        return (data['Type'])

         
    def readSplits():
        if splits.lastupdate != None:
            splits._ensureColumns()
            return
        today = date.today() 
        if splits.lastupdate != today:
            if os.path.exists(splits.datafilelocal):
                print('sys: read splits')
                splits.pdlocal = pd.read_csv(splits.datafilelocal)
                splits.pdlocal['update'] = pd.to_datetime(splits.pdlocal['update']).dt.date
                splits.lastupdate = today
                splits._ensureColumns()
            else:
                splits.pdlocal = pd.DataFrame()
                splits.lastupdate = today
                splits._ensureColumns()
            

    
