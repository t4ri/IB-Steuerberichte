import pandas as pd
import csvData
import os
import io
import time
import urllib
import urllib.request
import zipfile
from datetime import date, datetime, timedelta

CUR_MAP = {"CNH":"CNY"}

class currency():
    datapath = "./data/"
    datafile = datapath+"eurofxref-hist.csv"
    lastupdate = None
    pd = None

    def __init__(self,name):
        self.name = name
        currency.readCurrency()
        self.supported = self.isSupported()

    def isSupported(self):
        if self.name == 'EUR':
            return True
        waehrung = self.name
        if waehrung in CUR_MAP.keys():
            waehrung = CUR_MAP[waehrung]
        return waehrung in list(currency.pd.columns)
                  
    def readCurrency():
        if currency.lastupdate != None:
            return
        today = date.today() 
        getNewVersion = True
        agedays = 0
        if os.path.exists(currency.datafile):
            c_time = os.path.getmtime(currency.datafile)
            dt = datetime.fromtimestamp(c_time).date()
            agedays = int((date.today()-dt) / timedelta(days=1))
            getNewVersion = agedays > 5
        if getNewVersion:
            print('sys: Lese Devisendaten - alter in Tagen',agedays)
            req_url = 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip'
            print('sys:',req_url)
            try:
                http_response = urllib.request.urlopen(req_url)
                zip = zipfile.ZipFile(io.BytesIO(http_response.read()))
                zip.extractall(path=currency.datapath)  
            except Exception as error:
                print('sys: get currency error',error)
        if not os.path.exists(currency.datafile):
            currency.pd = None
            raise ValueError(
                'cuserr: EZB-Wechselkursdaten konnten nicht heruntergeladen werden '
                'und es ist keine lokale eurofxref-hist.csv vorhanden.'
            )

        try:
            rates = pd.read_csv(currency.datafile)
            rates.columns = rates.columns.str.strip()
            if 'Date' not in rates.columns:
                raise ValueError('Spalte Date fehlt')
            rates['Date'] = pd.to_datetime(rates['Date'], errors='raise').dt.date
            for column in rates.columns:
                if column != 'Date':
                    rates[column] = pd.to_numeric(rates[column], errors='coerce')
        except Exception as error:
            currency.pd = None
            raise ValueError(
                'cuserr: Die lokalen EZB-Wechselkursdaten konnten nicht gelesen werden.'
            ) from error

        currency.pd = rates
        currency.lastupdate = today
            

    def getEURRate(self, datum):
        if not self.supported:
            return 0.0
        if self.name == 'EUR':
            return 1.0
        waehrung = self.name
        if waehrung in CUR_MAP.keys():
            waehrung = CUR_MAP[waehrung]
        rates = currency.pd.loc[currency.pd['Date'] <= datum, ['Date', waehrung]].copy()
        rates[waehrung] = pd.to_numeric(rates[waehrung], errors='coerce')
        rates = rates[pd.notna(rates[waehrung]) & (rates[waehrung] > 0.0)]
        if rates.empty:
            raise ValueError(
                'cuserr: Kein gueltiger EZB-Wechselkurs fuer %s am oder vor dem %s vorhanden.'
                % (self.name, datum)
            )
        latest = rates.sort_values('Date').iloc[-1]
        return 1 / float(latest[waehrung])
