import report as re
import pandas as pd
import numpy as np 


class htmlReport():

    def __init__(self):
        self.reports = None

    def formOverview(self,s,props):
        return np.where(self.overviewColors, props, '')

    def _devisenHaltefrist(self, rep, overview, i, color):
        
        zeilen = [
            (181, 'in Id 180 enthaltene Devisenergebnisse innerhalb der Jahresfrist', rep.ertragInnerhalb),
            (182, 'in Id 180 enthaltene Devisenergebnisse au&szlig;erhalb der Jahresfrist '
                  '(bei unverzinstem Guthaben nicht steuerbar)', rep.ertragAusserhalb),
            (183, 'in Id 180 enthaltene Devisenergebnisse aus dem Anfangsbestand, '
                  'Haltedauer nicht ermittelbar', rep.ertragUnbekannt),
            (184, 'in Id 100 enthaltene Devisenergebnisse', rep.ertragInId100),
        ]
        for (id, text, betrag) in zeilen:
            if betrag is None or round(betrag,2) == 0:
                continue
            overview[i] = [id, text, round(betrag,2)]
            self.overviewColors.append(color)
            i+=1
        return i

    def _verzinsungsHinweis(self):
        
        if 'Devisen' not in self.reports or self.reports['Devisen'].ertrag is None:
            return
        haben = self.reports['Broker-Habenzinsen'] if 'Broker-Habenzinsen' in self.reports else None
        for w, dreport in re.mainReport.waehrungen.items():
            if w == 'EUR' or dreport.waehrung is None or dreport.ertrag is None:
                continue
            verzinst = False
            if haben is not None and haben.ertrag is not None and not haben.pdReport.empty \
                    and 'W&auml;hrung' in haben.pdReport.columns:
                zinsen = haben.pdReport[haben.pdReport['W&auml;hrung'] == w]
                verzinst = not zinsen.empty and (zinsen['Betrag'] > 0).any()
            if verzinst:
                hinweis = (f'Das {w}-Guthaben war verzinst. Nach BMF-Schreiben Rz. 131 gilt keine Haltefrist; '
                           'die Devisenergebnisse geh&ouml;ren in die Anlage KAP.')
            else:
                hinweis = (f'Keine {w}-Habenzinsen gefunden. Bei unverzinstem Guthaben geh&ouml;rt Id 181 in die '
                           'Anlage SO, Id 182 ist nicht steuerbar, Id 183 bitte anhand des Erwerbsdatums pr&uuml;fen.')
            re.mainReport.setCustomerInfo(hinweis, '')

    def createReport(self,disabled):
        overview = {}
        col = ['Id','Bedeutung','Betrag EUR']
        i = 1
        ertrag = 0   
        vz = 0
        transactions = 0
        for r in self.reports:
            if self.reports[r].ertrag != None and self.reports[r].ertragsRelevant:
                self.reports[r].calcErtrag()
                teilertrag = self.reports[r].ertrag
                ertrag += teilertrag
                
                transactions += self.reports[r].pdReport.index.size
        ertrag += self.reports['Devisen'].devisendirektertrag
        
        print('sys: Transactions',transactions)
        self.overviewColors = [True]
        lastColor = True
        overview[i] = [100, 'Summe Kapitalertr&auml;ge' , round(ertrag,2)]
        re.mainReport.gesamtertrag = ertrag
        self.statistic.setTotalErtrag('Gesamtertrag',ertrag,self.year)
        i+=1
        verluste = 0
        for r in self.reports:
            if self.reports[r].Termingeschaeft and self.reports[r].ertrag != None and self.reports[r].ertrag < 0 and r != "Optionen":
                verluste += self.reports[r].ertrag
        option = self.reports['Optionen']
        if option.ertrag != None:
            verluste += option.optionenverluste
        re.mainReport.terminverluste = verluste 
        overview[i] = [101, 'Id 100 ohne Verluste aus Termingesch&auml;ften', round(ertrag-verluste,2)]
        i+=1
        self.overviewColors.append(lastColor)
        overview[i] = [102, 'Verluste aus Termingesch&auml;ften', round(verluste,2)]
        i+=1
        self.overviewColors.append(lastColor)
        rindex = 0
        for r in self.reports:
            rindex+=1
            if r == 'Aktien':
                aktien = self.reports['Aktien']
                if aktien.ertrag != None:
                    lastColor = not lastColor
                    vs = 110
                    overview[i] = [110, 'in Id 100 enthaltene Aktien- und ETF-Ertr&auml;ge', round(aktien.ertrag,2)]
                    i+=1
                    self.statistic.setTotalErtrag('Aktienertrag',aktien.ertrag,self.year)
                    self.overviewColors.append(lastColor)
                    overview[i] = [111, f"in Id {vs} enthaltene Aktien-Gewinne", round(aktien.gewinnAktien,2)]
                    i+=1
                    self.overviewColors.append(lastColor)
                    overview[i] = [112, f"in Id {vs} enthaltene Aktien-Verluste", round(aktien.verlustAktien,2)]
                    i+=1
                    self.overviewColors.append(lastColor)
                    if aktien.gewinnETF != 0 or aktien.verlustETF != 0:
                        overview[i] = [113, f"in Id {vs} enthaltene ETF-Gewinne", round(aktien.gewinnETF,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                        overview[i] = [114, f"in Id {vs} enthaltene ETF-Verluste", round(aktien.verlustETF,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                    if aktien.gewinnUnbekannt != 0 or aktien.verlustUnbekannt != 0:
                        overview[i] = [115, f"in Id {vs} enthaltene Wertpapier-Gewinne ohne Zuordnung ETF oder Aktie", round(aktien.gewinnUnbekannt,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                        overview[i] = [116, f"in Id {vs} enthaltene Wertpapier-Verluste ohne Zuordnung ETF oder Aktie", round(aktien.verlustUnbekannt,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                    if aktien.ertragAktienLeerverkauf != 0:
                        overview[i] = [117, f"in Id {vs} enthaltene Aktien- und ETF-Leerverk&auml;ufe", round(aktien.ertragAktienLeerverkauf,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                    if aktien.devisenErtrag is not None and round(aktien.devisenErtrag,2) != 0:
                        overview[i] = [118, f"in Id {vs} enthaltene Devisenergebnisse der f&uuml;r Wertpapier-Transaktionen eingesetzten Fremdw&auml;hrung (nicht in Id 111 bis 117)", round(aktien.devisenErtrag,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                        if round(aktien.devisenErtrag,2) < 0:
                            
                            hinweis = ('Id 118 ist negativ: Bei Verwendung der Ausf&uuml;llhilfe bis Steuerjahr 2025 '
                                       'bitte den Betrag ohne Minuszeichen zus&auml;tzlich in Zeile 22 der Anlage KAP '
                                       '(Verluste ohne Verluste aus der Ver&auml;u&szlig;erung von Aktien) erfassen. '
                                       'Betroffene Transaktionen siehe Spalte Devisen Ertrag (EUR) in der Tabelle Aktien Transaktionen. '
                                       'Gilt nur bei verzinstem Fremdw&auml;hrungsguthaben; sonst siehe Id 181 und Anlage SO.')
                            for _, arow in aktien.pdReport.iterrows():
                                dev = arow['Devisen Ertrag (EUR)']
                                if pd.notna(dev) and round(dev,2) != 0:
                                    re.mainReport.setCustomerInfo(hinweis, arow['Tid'])
            elif r == 'Optionen':
                if option.ertrag != None:
                    lastColor = not lastColor
                    vs = 120
                    overview[i] = [120, 'in Id 100 enthaltene Ertr&auml;ge aus Optionshandel', round(option.ertrag,2)]
                    i+=1
                    self.statistic.setTotalErtrag('Optionenertrag',option.ertrag,self.year)
                    self.overviewColors.append(lastColor)
                    overview[i] = [121, f"in Id {vs} enthaltene Eink&uuml;nfte aus Stillhalterpr&auml;mien und Gewinne aus Optionshandel", round(option.ertrag-option.optionenverluste,2)]
                    i+=1
                    self.overviewColors.append(lastColor)
                    overview[i] = [122, f"in Id {vs} enthaltene Ertr&auml;ge als Stillhalter", round(option.ertragStillhalter,2)]
                    i+=1
                    self.statistic.setTotalErtrag('Stillhalterertrag',option.ertragStillhalter,self.year)
                    self.overviewColors.append(lastColor)
                    overview[i] = [123, f"in Id {vs} enthaltene Verluste aus Optionen", round(option.optionenverluste,2)]
                    i+=1
                    self.overviewColors.append(lastColor)
                    if option.ertragFutureOption != None:
                        overview[i] = [125, f"in Id {vs} enthaltene enthaltene Ertr&auml;ge aus Future Optionen", round(option.ertragFutureOption,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                        self.statistic.setTotalErtrag('Future Optionen',option.ertragFutureOption,self.year)
                    if option.ertragStockOption != None:
                        overview[i] = [127, f"in Id {vs} enthaltene enthaltene Ertr&auml;ge aus Aktien-/Index-Optionen", round(option.ertragStockOption,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                        self.statistic.setTotalErtrag('Stock Optionen',option.ertragStockOption,self.year)
                    if option.ertragoptionCashSettlement != None:
                        overview[i] = [129, f"in Id {vs} enthaltene enthaltene Ertr&auml;ge aus Cash Settlements",  round(option.ertragoptionCashSettlement,2)]
                        i+=1
                        self.overviewColors.append(lastColor)
                        self.statistic.setTotalErtrag('Optionen Barausgleich',option.ertragoptionCashSettlement,self.year)
                            
            elif r == 'Quellensteuer':
                rep = self.reports['Quellensteuer']
                steuern = 0
                if rep.steuerinland != None:
                    lastColor = not lastColor
                    self.overviewColors.append(lastColor)
                    overview[i] = [141, 'gezahlte Steuern in Deutschland', round(rep.steuerinland*-1,2)]
                    steuern += rep.steuerinland*-1
                    i+=1
                if rep.steuerausland != None:
                    if rep.steuerinland == None:
                        lastColor = not lastColor
                    self.overviewColors.append(lastColor)
                    overview[i] = [142, 'gezahlte Steuern im Ausland', round(rep.steuerausland*-1,2)]
                    steuern += rep.steuerausland*-1
                    i+=1
                if steuern != 0 and steuern != rep.steuerinland and steuern != rep.steuerausland:
                    self.overviewColors.append(lastColor)
                    overview[i] = [140, 'gezahlte Steuern Summe', round(steuern,2)]
                    i+=1
            else:
                rep = self.reports[r]   
                if r == 'Cash-Bericht':
                    rindex -= 1 
                elif rep.ertrag != None:
                    lastColor = not lastColor
                    self.overviewColors.append(lastColor)
                    if r == 'Broker-Habenzinsen':
                        vz = i
                        habenZinsen = rep.ertrag
                    if r == 'Devisen':
                        overview[i] = [150, 'in Id 100 enthaltene direkte Devisenertr&auml;ge', rep.devisendirektertrag]
                        self.overviewColors.append(lastColor)
                        i+=1
                        overview[i] = [151, 'in Id 100 enthaltene Abschluss-Devisenertr&auml;ge', rep.devisenabschluss]
                        self.overviewColors.append(lastColor)
                        i+=1                        
                    if r == 'Verleihzinsen':
                        
                        if vz > 0 and habenZinsen >= rep.ertrag:
                            overview[i] = [160, f"in Id 100 enthaltene " + rep.getSummaryText(), round(rep.ertrag,2)]
                            lastColor = not lastColor
                            self.overviewColors[len(self.overviewColors)-1] = lastColor    
                        elif vz > 0 and habenZinsen < rep.ertrag:
                            overview[i] = [160, f"in Id 100 enthaltene " + rep.getSummaryText() + " (ohne Fehlbetrag: " + str(round(rep.ertrag - habenZinsen,2)) + " EUR)" , round(habenZinsen,2)]
                            lastColor = not lastColor
                            self.overviewColors[len(self.overviewColors)-1] = lastColor    
                        elif rep.ertragsRelevant:
                            overview[i] = [160, "in Id 100 enthaltene " + rep.ertragsText() + rep.getSummaryText(), round(rep.ertrag,2)]
                        else:
                            overview[i] = [160, rep.ertragsText() + rep.getSummaryText(), round(rep.ertrag,2)]
                            print('sys: unklare Zinszuordnung')
                    elif r == 'Sonstige Gebuehren':
                        overview[i] = [170, 'Sonstige Geb&uuml;hren', round(rep.ertrag,2)]
                    elif self.reports[r].ertragsRelevant:
                        overview[i] = [200 + rindex, 'in Id 100 enthaltene ' + rep.ertragsText() + rep.getSummaryText(), round(rep.ertrag,2)]
                    elif r.find("zinsen")>0:
                        overview[i] = [200 + rindex, rep.getSummaryText(), round(rep.ertrag,2)]
                    else:
                        overview[i] = [180, rep.getSummaryText(), round(rep.ertrag,2)]
                    self.statistic.setTotalErtrag(rep.getSummaryText(),rep.ertrag,self.year)
                    i+=1
                    if r == 'Devisen':
                        i = self._devisenHaltefrist(rep, overview, i, lastColor)
                
        self.berichtswerte = {id: betrag for id, _, betrag in overview.values()}
        self._verzinsungsHinweis()
        tablelist = [('<section>','&Uuml;bersicht')]
        dfOverview = pd.DataFrame.from_dict(overview,orient='index',columns=col)
        dfOverview = dfOverview.style.format(precision=2, decimal=",")\
                        .set_properties(**{'text-align': 'right'}, subset=['Betrag EUR'])\
                        .apply(self.formOverview, props='background-color:ghostwhite', axis=0)
        htmls = dfOverview.to_html().replace('<table ','<table class="table" ')
        headline = '<h4><strong>Ertrags&uuml;bersicht</strong></h4>'
        tablelist.append((htmls,headline))
        
        

        
        

        for r in self.reports:
            if self.reports[r].ertrag != None:
                ret = self.reports[r].getHTML()
                if ret == None:
                    continue
                tablelist.append(('<section>',self.reports[r].getSummaryText()))
                if len(ret) == 2:                    
                    tablelist.append(ret)
                else:
                    (htm,head,s) = ret
                    tablelist.append((htm,head))
                    for i in range(1,s):
                        tablelist.append(self.reports[r].getHTML(i))
                        
        tablelist.append(('<section>','Abk&uuml;rzungen und Anmerkungen'))
        tablelist.append(re.mainReport.getHTMLAbr())
        tablelist.append(re.mainReport.getHTMLAbr2())
        tablelist.append(re.mainReport.getHTMLIBAbr())
        
        if len(re.mainReport.cusInfo) > 0:
            info = {'Anmerkung':[], 'Tid':[]}
            for i in re.mainReport.cusInfo:
                info['Anmerkung'].append(i)
                info['Tid'].append(str(re.mainReport.cusInfo[i])[1:-1])
            df = pd.DataFrame(info)
            dfs = df.style.hide()\
                    .apply(re.mainReport.formAlternate, props='background-color:ghostwhite', axis=0)\
                    .set_table_styles([{'selector':'tr','props':'font-size: 0.75em;'}])
            htm = dfs.to_html().replace('<table ','<table class="table" ')
        else:
            htm = None
        headline = '<h4><strong>Anmerkungen</strong></h4>'
        tablelist.append((htm,headline))

        if not disabled:
            re.mainReport.data.writeHTML_IBReport('uebersicht',tablelist,transactions)

