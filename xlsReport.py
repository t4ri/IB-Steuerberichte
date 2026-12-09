import report as re
import pandas as pd
import numpy as np 
import os
from openpyxl import load_workbook
from openpyxl.styles import NamedStyle, PatternFill, Font
from openpyxl.workbook.properties import CalcProperties



class xlsReport():

    def __init__(self,excelpath,timestamp,mainReport):
        self.reports = None
        self.excel_path = excelpath
        self.excel_source = f"{mainReport.data.dataPath}forg.xlsx"
        if mainReport.multikonto:
            kontoname = f"{mainReport.aktivesKonto}_"
        else:
            kontoname = ""
        self.dest_file = self.excel_path+kontoname+'ExcelReport_'+timestamp+".xlsx"

    def checkDelta(self,typ,org,test,hinweis):
        if org != None and org != 0 and org != test:
            pdelta = abs(test/org-1)
            if pdelta > 0.02 and abs(org) > 1.0:
                raise ValueError(f"syserr: {typ} Delta, {hinweis} xls={test} | html={org} | delta={pdelta*100}%")

    def mainCheckDelta(self,typ):
        if re.mainReport.reports[typ].ertrag != None:
            
            self.checkDelta(typ, re.mainReport.reports[typ].ertrag,self.gtransaction[self.gtransaction['Typ'] == typ]['Ertrag (EUR)'].sum(),typ)

        
    def createReport(self):
        
        overview = {}
        i = 1
        verluste = 0
        self.gtransaction = pd.DataFrame()
        for r in self.reports:  
            tr = self.reports[r].getTransactionsDetailed().copy()
            if not tr.empty:
                tr['Datum'] = pd.to_datetime(tr['Datum'], errors='coerce', dayfirst=True).dt.date
                
                self.gtransaction = pd.concat([self.gtransaction,tr],ignore_index=True)

        
        if self.gtransaction.empty:
            return

        self.saveExcelReport()
        
        
        if re.mainReport.reports['Aktien'].ertrag != None:
            
            wp = self.gtransaction['Ertrag (EUR)'] - self.gtransaction['Devisen Ertrag (EUR)'].fillna(0.0)
            
            self.checkDelta("Aktien",re.mainReport.reports['Aktien'].ertrag,\
                            self.gtransaction[self.gtransaction['Typ'] == 'Aktien']['Ertrag (EUR)'].sum(),\
                            "Aktien- und ETF-Ertrag")
            
            self.checkDelta("Aktiengewinn",re.mainReport.reports['Aktien'].gewinnAktien,\
                            wp[(self.gtransaction['Ertragsart'] == '#Aktie') & (wp > 0)].sum(),\
                            "Aktien Gewinn")
            
            self.checkDelta("Aktienverlust",re.mainReport.reports['Aktien'].verlustAktien,\
                            wp[(self.gtransaction['Ertragsart'] == '#Aktie') & (wp < 0)].sum(),\
                            "Aktien Verlust")
            
            self.checkDelta("ETF-Gewinn",re.mainReport.reports['Aktien'].gewinnETF,\
                            wp[(self.gtransaction['Ertragsart'] == '#ETF') & (wp > 0)].sum(),\
                            "ETF Gewinn")
            
            self.checkDelta("ETF-Verlust",re.mainReport.reports['Aktien'].verlustETF,\
                            wp[(self.gtransaction['Ertragsart'] == '#ETF') & (wp < 0)].sum(),\
                            "ETF Verlust")
            
            self.checkDelta("unbekannter Gewinn Aktien",re.mainReport.reports['Aktien'].gewinnUnbekannt,\
                            wp[(self.gtransaction['Ertragsart'] == '#-') & (wp > 0)].sum(),\
                            "unbekannter Gewinn")
            
            self.checkDelta("unbekannter Verlust Aktien",re.mainReport.reports['Aktien'].verlustUnbekannt,\
                            wp[(self.gtransaction['Ertragsart'] == '#-') & (wp < 0)].sum(),\
                            "unbekannter Verlust")
            
            self.checkDelta("Devisen Aktien",re.mainReport.reports['Aktien'].devisenErtrag,\
                            self.gtransaction[self.gtransaction['Typ'] == 'Aktien']['Devisen Ertrag (EUR)'].sum(),\
                            "Devisenergebnis Aktien")
        if re.mainReport.reports['Optionen'].ertrag != None:
            
            eo = self.gtransaction[(self.gtransaction['Typ'] == 'Aktien- und Indexoptionen') & (self.gtransaction['Ertragsart'] == '#Option')]['Ertrag (EUR)'].sum()
            self.checkDelta("Aktien Optionen",re.mainReport.reports['Optionen'].ertragStockOption,eo,"Ertrag Optionen")
            
            es = self.gtransaction[self.gtransaction['Ertragsart'] == '#Stillhalter']['Ertrag (EUR)'].sum()
            self.checkDelta("Stillhalter",re.mainReport.reports['Optionen'].ertragStillhalter,es,"Ertrag Stillhalter")
            
            efo = self.gtransaction[(self.gtransaction['Typ'] == 'Optionen auf Futures') & (self.gtransaction['Ertragsart'] == '#Option')]['Ertrag (EUR)'].sum()
            self.checkDelta("Future Optionen",re.mainReport.reports['Optionen'].ertragFutureOption,efo,"Ertrag Future Optionen")
            
            ecs = self.gtransaction[self.gtransaction['Typ'] == 'Optionen Cash Settlements']['Ertrag (EUR)'].sum()
            self.checkDelta("Cash Settlements",re.mainReport.reports['Optionen'].ertragoptionCashSettlement,ecs,"Ertrag Cash Settlements")
            
            ef = 0
            if re.mainReport.reports['Futures'].ertrag != None:
                ef = self.gtransaction[self.gtransaction['Typ'] == 'Futures']['Ertrag (EUR)'].sum()
            
            opttotal = eo + efo + ecs + es
            ov = opttotal if opttotal < 0 else 0
            tv = ov
            tv += ef if ef < 0 else 0
            self.checkDelta("Optionen",re.mainReport.reports['Optionen'].optionenverluste,ov,"Verluste Optionen")
            self.checkDelta("Optionen",re.mainReport.reports['Optionen'].terminverluste,tv,"Verluste Termingeschäfte")
            
            self.checkDelta("Optionen",re.mainReport.reports['Optionen'].ertrag,opttotal,"Ertrag Optionen")
        
        
        self.checkDelta("Devisen",re.mainReport.reports['Devisen'].devisendirektertrag,\
                        self.gtransaction[self.gtransaction['Typ'] == 'Devisen-Ertrag']['Ertrag (EUR)'].sum(),\
                        "Ertrag Devisen")
        
        devisen = re.mainReport.reports['Devisen']
        spalteInnerhalb = 'Devisen Ertrag innerhalb Jahresfrist (EUR)'
        if devisen.ertrag != None and spalteInnerhalb in self.gtransaction.columns:
            nichtId100 = self.gtransaction['Typ'].isin(['Broker-Sollzinsen','Sonstige Gebuehren','Quellensteuer'])
            direkt = self.gtransaction[self.gtransaction['Typ'] == 'Devisen-Ertrag']['Ertrag (EUR)'].sum()
            
            xls184 = direkt + self.gtransaction[~nichtId100]['Devisen Ertrag (EUR)'].fillna(0.0).sum()
            self.checkDelta("Devisen Id 184",devisen.ertragInId100,xls184,"in Id 100 enthaltene Devisenergebnisse")
            
            xls181 = self.gtransaction[spalteInnerhalb].fillna(0.0).sum()
            self.checkDelta("Devisen Id 181",devisen.ertragInnerhalb + devisen.ertragInnerhalbOhneId180,xls181,\
                            "Devisenergebnisse innerhalb der Jahresfrist")
        
        broker_sollzinsen = self.gtransaction[self.gtransaction['Typ'] == 'Broker-Sollzinsen']['Ertrag (EUR)'].sum()
        sonst_geb = self.gtransaction[self.gtransaction['Typ'] == 'Sonstige Gebuehren']['Ertrag (EUR)'].sum()
        gez_steuern = self.gtransaction[self.gtransaction['Typ'] == 'Quellensteuer']['Ertrag (EUR)'].sum()
        self.checkDelta("Gesamtertrag",re.mainReport.gesamtertrag,\
                        self.gtransaction['Ertrag (EUR)'].sum() - broker_sollzinsen - sonst_geb - gez_steuern,\
                        "Gesamtertrag")
        for r in self.reports:
            if r == 'Optionen' or r == "Aktien" or not self.reports[r].ertragsRelevant:
                continue
            if self.reports[r].ertrag != None:
                self.mainCheckDelta(r)
        

    def saveExcelReport(self):   
        
        
        if os.path.exists(self.dest_file):
            os.unlink(self.dest_file)
        try:
            wb = load_workbook(self.excel_source) 
        except Exception as e:
            raise ValueError(f'syserr: excel Template {self.excel_source} konnte nicht geladen werden. {e}')        
        try:
            wb.save(self.dest_file)
            wb.close()
        except Exception as e:
            raise ValueError(f'syserr: excel {self.dest_file} konnte nicht gespeichert werden. {e}')        

        nsheet_name = "Transaktionen"
        
        if nsheet_name in wb.sheetnames:
            std_sheet = wb[nsheet_name]
            wb.remove(std_sheet)

        flags = self.gtransaction['Flag'] 
        subsymbol = self.gtransaction['subsymbol'] 
        self.gtransaction = self.gtransaction.drop(columns=['Flag','subsymbol'])

        
        with pd.ExcelWriter(self.dest_file, engine="openpyxl", if_sheet_exists="overlay", mode="a") as writer:
            self.gtransaction.to_excel(writer, sheet_name=nsheet_name, index=False)
        collist = self.gtransaction.columns
        colcount = len(self.gtransaction.columns)
        
        wb = load_workbook(self.dest_file)  
        sheet = wb[nsheet_name]  
        wb._sheets.insert(0, wb._sheets.pop(wb.sheetnames.index(nsheet_name)))  

        
        if "Buchhaltung1" not in wb.named_styles:
            buchhaltung_style1 = NamedStyle(name="Buchhaltung1")
            buchhaltung_style1.number_format = '_-€* #,##0.00_-;[Red]-€* #,##0.00_-' 
            wb.add_named_style(buchhaltung_style1)
        if "Buchhaltung2" not in wb.named_styles:
            buchhaltung_style2 = NamedStyle(name="Buchhaltung2")
            buchhaltung_style2.number_format = '_-* #,##0.00_-;[Red]-* #,##0.00_-' 
            wb.add_named_style(buchhaltung_style2)
        if "Buchhaltung3" not in wb.named_styles:
            buchhaltung_style3 = NamedStyle(name="Buchhaltung3")
            buchhaltung_style3.number_format = '0.##0'
            wb.add_named_style(buchhaltung_style3)

        
        color_dg = PatternFill(start_color="AEAAAA",  
                                 end_color="AEAAAA",
                                 fill_type="solid")
        color_lg = PatternFill(start_color="F2F2F2",  
                                 end_color="F2F2F2",
                                 fill_type="solid")
        color_ye = PatternFill(start_color="FFFF00",  
                                 end_color="FFFF00",
                                 fill_type="solid")
        
        
        last_sym = None
        color = None
        bold_font = Font(bold=True)
        max_length = {}                 
        for col in sheet.columns:
            col_letter = col[0].column_letter  
            max_length[col_letter] = 0
        i=-1
        for row in sheet.iter_rows(min_row=1, max_row=sheet.max_row, min_col=1, max_col=colcount): 
            
            if i>=0 and i < len(subsymbol) and subsymbol[i]:
                sym = subsymbol[i]
            else:
                sym = row[4].value
            if last_sym != sym:
                if color == None:
                    color = color_lg
                else:
                    color = None
                last_sym = sym
            f = 0
            if i>=0 and i < len(flags):
                f = flags[i]
            i += 1
            for cell in row:
                if collist[cell.column-1] == "E/A":
                    cell.style = "Buchhaltung2"
                elif collist[cell.column-1] == "EUR Rate":
                    cell.style = "Buchhaltung3"
                
                elif collist[cell.column-1].find('(EUR)') >= 0:
                    cell.style = "Buchhaltung1"
                if cell.row == 1:
                    cell.fill = color_dg
                    cell.font = bold_font
                elif f == 1:
                    cell.fill = color_ye
                elif color != None:
                    cell.fill = color    
                if cell.value:
                    max_length[cell.column_letter] = max(max_length[cell.column_letter], len(str(cell.value)))

        for col in sheet.columns:
            
            col_letter = col[0].column_letter
            sheet.column_dimensions[col_letter].width = max_length[col_letter] + 3

        sheet.freeze_panes = "A2"
        wb.calc_properties = CalcProperties(calcMode="auto")
        wb.active = sheet

        wb.save(self.dest_file)  
        wb.close()
    
            
