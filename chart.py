import pandas as pd



def setValue(value,unit,idd,psize,fontsize,color):
    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '" height="60px"></canvas></div>' + '''
    <script>
        var c = document.getElementById("ID_''' + idd + '''" );
        var ctx = c.getContext("2d");
        ctx.font = "''' + str(fontsize) + '''px Arial";
        ctx.fillStyle = "''' + color + '''";
        ctx.fillText("''' + str(value) + " " + unit + '''", 10, 50);
    </script> '''
    return htm

def setRadar(datag,datal,name,valuesg,valuesl,unit,idd,psize,colorg1,colorg2,colorl1,colorl2):
    types = datag[name]                       
    valg = ""
    vall = ""
    nam = ""
    for t in types:
        v = datag.loc[datag[name]==t][valuesg]
        v = int(v.iloc[0])
        nam += '\''+t+'\','
        valg += str(v) + ','
        v = datal.loc[datal[name]==t][valuesl]
        if len(v.index) == 1:
            v = int(v.iloc[0])
            vall += str(v) + ','
        else:
            vall += '0,'
    nam = nam[:-1]
    vall = vall[:-1]
    valg = valg[:-1]
    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '"></canvas></div>' + '''
    <script>
        const ctx_''' + idd + ''' = document.getElementById(''' + '\'ID_' + idd + '\'' + ''' );
        const data_''' + idd + ''' = {
          labels: [''' + nam + '''],
          datasets: [{
            label: 'deine Gewinne pro Transaktion',
            data: [''' + vall + '''],
            fill: true,
            backgroundColor: "''' + colorl2 + '''",
            borderColor: "''' + colorl1 + '''",
            pointBackgroundColor: "''' + colorl1 + '''",
            pointBorderColor: '#fff',
            pointHoverBackgroundColor: '#fff',
            pointHoverBorderColor: "''' + colorl1 + '''"
          }, {
            label: 'Community Gewinne pro Transaktion',
            data: [''' + valg + '''],
            fill: true,
            backgroundColor: "''' + colorg2 + '''",
            borderColor: "''' + colorg1 + '''",
            pointBackgroundColor: "''' + colorg1 + '''",
            pointBorderColor: '#fff',
            pointHoverBackgroundColor: '#fff',
            pointHoverBorderColor: "''' + colorg1 + '''"
          }]
        }; 
        const config_''' + idd + ''' = {
          type: 'radar',
          data: data_''' + idd + ''',
          options: {
            elements: {
              line: {
                borderWidth: 3
              }
            }
          },
        };  '''
    htm += 'new Chart(ctx_'+ idd + ', config_'+ idd + '); </script>'

    return htm


def setOptionDiagram(data,names,idd,psize,color,unit):   
    labels = ''
    for option in data:
        labels += '{ label: "' + option + '", data: ['
        val = ''
        for v in data[option]:
            val += str(round(v,2)) + ','
        val = val[:-1]
        if option == 'Mittelwert':
            labels += val + '], fill: false, borderColor: "' + color + '", borderDash: [5, 5],},'
        else:
            labels += val + '], fill: false, borderColor: "' + color + '",},'
    labels = labels[:-1]
    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '"></canvas></div>' + '''
    <script>
        const ctx_''' + idd + ''' = document.getElementById(''' + '\'ID_' + idd + '\'' + ''' );
        const data_''' + idd + ''' = {
          labels: [''' + names + '''],
          datasets: [ ''' + labels + ''']
        }; 
        const options_''' + idd + ''' = {
            scales: {
                y: {
                    ticks: {
                        callback: function(value, index, ticks) {
                            return value.toFixed(2)+"''' + unit + '''";
                        }
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
            },            
            elements: {
              line: {
                borderWidth: 2
              }
            }
        };
        const config_''' + idd + ''' = {
          type: 'line',
          data: data_''' + idd + ''',
          options: options_''' + idd + '''
        };  '''
    htm += 'new Chart(ctx_'+ idd + ', config_'+ idd + '); </script>'

    return htm


def setLineChart(datag,datal,name,description,valuesg,valuesl,unit,idd,psize,colorg,colorl,limit=0,divg=1.0,divl=1.0):
    types = datag[name].to_list()  
    valg = ""
    vall = ""
    nam = ""
    divl = max(1,divl)
        
    for t in types:
        if len(t) > 0:            
            v = datag.loc[datag[name]==t][valuesg]
            v = int(int(v.iloc[0])/divg)
            if abs(v)>limit:
                valg += '\''+str(v) + '\','
                v = datal.loc[datal[name]==t][valuesl]
                if len(v.index) == 1:
                    v = int(int(v.iloc[0])/divl)
                    vall += str(v) + ','
                else:
                    vall += '0,'
                label = t.replace("&auml;", "ä").replace("_", " ")
                nam += '\''+label+'\','
    nam = nam[:-1]
    vall = vall[:-1]
    valg = valg[:-1]
    if len(nam) == 0:
        return ''
    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '"></canvas></div>' + '''
    <script>
        const ctx_''' + idd + ''' = document.getElementById(''' + '\'ID_' + idd + '\'' + ''' );
        const data_''' + idd + ''' = {
            labels: [''' + nam + '''],
            datasets: [{
                label: "deine ''' + description + '''",
                data: [''' + vall + '''],
                backgroundColor: "''' + colorl + '''",
                borderColor: "''' + colorl + '''",
                tension: 0.1
            },{
                label: "Community ''' + description + '''",
                data: [''' + valg + '''],
                backgroundColor: "''' + colorg + '''",
                borderColor: "''' + colorg + '''",
                tension: 0.1
            }]
        };
        const options_''' + idd + ''' = {
            scales: {
                y: {
                    ticks: {
                        callback: function(value, index, ticks) {
                            return value+"''' + unit + '''";
                        }
                    }
                }
            }
        };
        const config_''' + idd + ''' = {
            type: 'line',
            data: data_''' + idd + ''',
            options: options_''' + idd + '''
        };'''
    htm += 'new Chart(ctx_'+ idd + ', config_'+ idd + '); </script>'
    return htm



def setTTWRORLineChart(data,idd,psize):
    colors = {'Aktien':'#407fb7','Optionen':'#00549f','Futures':'#45A29F','CFDs':'#66FCF1','Anleihen':'#f4c00c',\
              'Dividenden':'#86C232','Ausgleichszahlungen':'#FDF5DF','US-Schatzanweisung':'#FF6C28',\
              'Treasury Bills':'#C29282','Optionsscheine':'#15ffbc','Forex-CFDs':'#0C44E3',\
              'Broker-Sollzinsen':'#CF1C18','Broker-Habenzinsen':'#5EBEC4','Verleihzinsen':'#28767B','Quellensteuer':'#F92C85',\
              'Sonstige Gebuehren':'#fdc5f6','Devisen':'#BD8886','Sonstige':'#151923'} 
    val = {}
    dates = ""
    lasttype = None
    lastvalue = None
    typelist = list(set(data['type']))
    for t in typelist:
        val[t] = ""
    for index,row in data.iterrows():
        st = row['type']
        if st == 'Start':
            lastvalue = str(row['ttwror'])
            continue
        for t in typelist:
            if lasttype == t or st == t:
                val[t] += '\''+ lastvalue + '\','
            else:
                val[t] += '\'NaN\','
        week = row['Datum'].isocalendar()[1]
        dates += '\'KW'+ str(week) + ' ' + row['Datum'].strftime("%Y") + '\','
        lasttype = st
        lastvalue = str(row['ttwror'])
    for t in typelist:
        val[t] = val[t][:-1]
    dates = dates[:-1]
    if len(val) == 0:
        return ''
    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '"></canvas></div>' + '''
    <script>
        const ctx_''' + idd + ''' = document.getElementById(''' + '\'ID_' + idd + '\'' + ''' );
        const data_''' + idd + ''' = {
            labels: [''' + dates + '''],
            datasets: ['''
    for t in typelist:
        if t=='Start':
            continue
        if t in colors:
            color = colors[t]
        else:
            color = colors['Sonstige']
        htm += '{label: "'+t+'", data: ['+val[t]+'], borderColor: "'+color+'", backgroundColor: "'+color+'", spanGaps: false, fill: true, tension: 0.1 }, '
    htm += ''']
        };
        const options_''' + idd + ''' = {
            scales: { y: { ticks: { callback: function(value, index, ticks) { return value+"%"; } } } },
            elements: { line: { borderWidth: 1 } },
            fill: false,
            interaction: { intersect: false },
            radius: 0
        };
        const config_''' + idd + ''' = {
            type: 'line',
            data: data_''' + idd + ''',
            options: options_''' + idd + '''
        };'''
    htm += 'new Chart(ctx_'+ idd + ', config_'+ idd + '); </script>'
    return htm



def setDoughnut(data,name,values,description,unit,idd,psize,colors):
    data = data.sort_values(by=[values],ascending=False) 
    
    sizeColors = len(colors)
    types = data[name]  
    sizeTypes = len(types)
    val = ""
    col = ""
    nam = ""
    i=0
    s = 0
    for t in types:
        if i < sizeColors:
            v = int(round(data.loc[data[name]==t][values].iloc[0],0))
            s += v
            col += '\''+colors[i]+'\','
            
            if v>0:
                if (i < sizeColors-1 or sizeTypes <= sizeColors):
                    nam += '\''+t+'\','
                    val += '\''+str(v) + '\','
                else:
                    nam += '\'Sonstige\','
                    val += '\''+str(100-s)+ '\','
                    break
        i += 1
    nam = nam[:-1]
    val = val[:-1]
    col = col[:-1]
    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '"></canvas></div>' + '''
    <script>
        const ctx_''' + idd + ''' = document.getElementById(''' + '\'ID_' + idd + '\'' + ''' );
        const data_''' + idd + ''' = {
            labels: [''' + nam + '''],
            datasets: [{
                label: "''' + description + '''",
                data: [''' + val + '''],
                backgroundColor: [''' + col + '''],
                hoverOffset: 20
            }]
            };
            const options_''' + idd + ''' = {
            plugins: {
                tooltip: {
                    callbacks: {
                        label: (item) =>
                            `${item.dataset.label}: ${item.formattedValue} ''' + unit + '''`,
                },
            },
            legend: {
                display: true,
                labels: {
                    generateLabels: function (chart) {
                        return chart.data.labels.
                            map(function (label, i) {
                                let backgroundColor = chart.data.
                                    datasets[0].backgroundColor[i];
                                return {
                                    text: label + ': ' + chart.data.datasets[0].data[i] + ''' + '\'' + unit + '\'' + ''',
                                    fillStyle: backgroundColor
                                };
                            });
                        }
                    }
                },
            },
        }
        const config_''' + idd + ''' = {
            type: 'doughnut',
            data: data_''' + idd + ''',
            options: options_''' + idd + '''
        };'''
    htm += 'new Chart(ctx_'+ idd + ', config_'+ idd + '); </script>'
    return htm

def setMultiChart(data,v1,v2,v1name,v2name,v1unit,v2unit,idd,psize,col):
    val1 = ''
    val2 = ''
    nam = ''
    i = 0
    for index,row in data.iterrows():
        val1 += '\''+str(round(row[v1],2)) + '\','
        val2 += '\''+str(round(row[v2],2)) + '\','
        nam += '\''+row['transaction']+'\','
        i += 1
        if i>9:
            break
    nam = nam[:-1]
    val1 = val1[:-1]
    val2 = val2[:-1]
    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '"></canvas></div>' + '''
    <script>
        const ctx_''' + idd + ''' = document.getElementById(''' + '\'ID_' + idd + '\'' + ''' );
        const data_''' + idd + ''' = {
          labels: ['''+nam+'''],
          datasets: [{
            label: "'''+v1name+'''",
            data: ['''+val1+'''],
            borderColor: "'''+col+'''",
            backgroundColor: "'''+col+'''80",
            borderWidth: 1,
            yAxisID: 'y1',
            order: 0
          },{
            label: "'''+v2name+'''",
            data: ['''+val2+'''],
            borderColor: "'''+col+'''",
            backgroundColor: "'''+col+'''",
            type: 'line',
            yAxisID: 'y2',
            order: 1
          }]        
        };
        const options_''' + idd + ''' = {
            scales: {
              y1: {
                position: 'left',
                ticks: {
                    callback: function(value, index, ticks) {
                        return value+"'''+v1unit+'''"; }
                }
              },
              y2: {
                position: 'right',
                ticks: {
                    callback: function(value, index, ticks) {
                        return value+"'''+v2unit+'''"; }
                },
                grid: {
                  drawOnChartArea: false
                }
              }
            }
        };
        
        const config_''' + idd + ''' = {
            type: 'bar',
            data: data_''' + idd + ''',
            options: options_''' + idd + '''
        };'''
    htm += 'new Chart(ctx_'+ idd + ', config_'+ idd + '); </script>'
    return htm

def setMultiBarChart(name,data1,data2,v1,v2,v1name,v2name,unit,col1,col2,idd,psize):
    val1 = ''
    val2 = ''
    nam = ''
    nameList = []
    i = 0
    for index,row in data1.iterrows():
        val1 += '\''+str(round(row[v1],2)) + '\','
        nam += '\''+row[name]+'\','
        nameList.append(row[name])
        i += 1
        if i>9:
            break
    nam = nam[:-1]
    val1 = val1[:-1]
    for n in nameList:
        v = data2.loc[data2[name]==n]
        if len(v.index) > 0:
            v = float(v.iloc[0][v2])
        else:
            v = 0.0
        val2 += '\''+str(round(v,2)) + '\','
    val2 = val2[:-1]

    htm = '<div style="width:'+str(psize)+'px;"><canvas id="ID_' + idd + '"></canvas></div>' + '''
    <script>
        const ctx_''' + idd + ''' = document.getElementById(''' + '\'ID_' + idd + '\'' + ''' );
        const data_''' + idd + ''' = {
          labels: ['''+nam+'''],
          datasets: [{
            label: "'''+v2name+'''",
            data: ['''+val2+'''],
            borderColor: "'''+col2+'''",
            backgroundColor: "'''+col2+'''80",
            borderWidth: 1,
            order: 0
          },{
            label: "'''+v1name+'''",
            data: ['''+val1+'''],
            borderColor: "'''+col1+'''",
            backgroundColor: "'''+col1+'''",
            order: 1
          }]        
        };
        const options_''' + idd + ''' = {
            scales: {
              y: {
                position: 'left',
                ticks: {
                    callback: function(value, index, ticks) {
                        return value+"'''+unit+'''"; }
                }
              }
            }
        };
        
        const config_''' + idd + ''' = {
            type: 'bar',
            data: data_''' + idd + ''',
            options: options_''' + idd + '''
        };'''
    htm += 'new Chart(ctx_'+ idd + ', config_'+ idd + '); </script>'
    return htm

