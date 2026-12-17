// Run from repository root in a Node environment with @oai/artifact-tool.
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool'
import fs from 'node:fs/promises'
const w=Workbook.create({defaultFont:'Helvetica Neue'})
const s=w.worksheets.add('Monthly'), d=w.worksheets.add('Daily')
const rows=(await fs.readFile('dashboards/daily.csv','utf8')).trim().split('\n').slice(1).map(r=>r.split(','))
const font={name:'Helvetica Neue',size:10,color:'#182E4D'}
for(const [a,title,last] of [[s,'Olist monthly merchandise performance','H'],[d,'Order activity by purchase date','F']]){
 a.showGridLines=false
 const f=a.getRange('A1:'+last+(a===s?45:614)).format
 f.font=font
 f.columnWidth=17
 f.rowHeight=17
 f.verticalAlignment='center'
 a.getRange('A1').format.columnWidth=2
 a.getRange('B2').values=[[title]]
 a.getRange('B2').format.font={...font,size:14,bold:true}
 a.getRange('B2').format.rowHeight=25
 a.getRange('B2:'+last+'2').format.borders={bottom:{style:'thin',color:'#CCD7E4'}}
 a.getRange('B3').values=[[a.name]]
 a.getRange('A6').values=[['x']]
 a.getRange('A6').format.font.color='#CFD6DC'
 a.getRange('B6:'+last+'6').format={fill:'#F2F2F2',font:{...font,bold:true},horizontalAlignment:'center'}
}
d.getRange('B5').formulas=[['=HYPERLINK("https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce","Olist on Kaggle, CC BY-NC-SA 4.0")']]
d.getRange('B5').format.font={...font,underline:'single',color:'#255BB4'}
d.getRange('B6:F6').values=[['Date','GMV (R$)','Orders','First orders','Quality']]
d.getRange('B7:F614').values=rows.map(r=>[Date.parse(r[0])/86400000+25569,+r[1],+r[2],+r[5],r[11]])
d.getRange('B7:B614').setNumberFormat('yyyy-mm-dd')
d.getRange('C7:C614').setNumberFormat('#,##0.00')
d.getRange('D7:E614').setNumberFormat('#,##0')
d.tables.add('B6:F614',true,'OrdersDaily').showFilterButton=true
d.freezePanes.freezeRows(6)
s.getRange('B5').values=[['Check flagged days before comparing months. January 2017 and August 2018 have incomplete coverage.']]
s.getRange('B6:H6').values=[['Month','GMV (R$)','Orders','AOV (R$)','GMV growth','First order %','Flagged days']]
const months=[...new Set(rows.map(r=>r[0].slice(0,7)))]
for(const [i,m] of months.entries()){
 const j=i+7,lo=7+rows.findIndex(r=>r[0].startsWith(m)),hi=7+rows.findLastIndex(r=>r[0].startsWith(m))
 const range=c=>'Daily!'+c+lo+':'+c+hi
 s.getRange('B'+j).values=[[m]]
 s.getRange('C'+j+':H'+j).formulas=[['=SUM('+range('C')+')','=SUM('+range('D')+')','=IF(D'+j+'=0,"n.a.",C'+j+'/D'+j+')',i?'=IF(C'+(j-1)+'=0,"n.a.",C'+j+'/C'+(j-1)+'-1)':null,'=IF(D'+j+'=0,"n.a.",SUM('+range('E')+')/D'+j+')','=COUNTIFS('+range('F')+', "<>OK")']]
}
s.getRange('C7:C26').setNumberFormat('#,##0.00')
s.getRange('D7:D26').setNumberFormat('#,##0')
s.getRange('E7:E26').setNumberFormat('0.00')
s.getRange('F7:G26').setNumberFormat('0.0%')
s.getRange('C7:H26').format.horizontalAlignment='right'
s.getRange('H7:H26').conditionalFormats.add('cellIs',{operator:'greaterThan',formula:0,format:{fill:'#FFF2D4'}})
s.getRange('B28').values=[['GMV excludes freight and includes later cancellations. First orders use each buyer’s earliest observed basket.']]
const chart=s.charts.add('line',s.getRange('B6:C26'))
chart.title='Monthly merchandise value (R$)'
chart.hasLegend=false
chart.setPosition('B30','H43')
chart.titleTextStyle.typeface=font.name
chart.titleTextStyle.fontSize=12
chart.series.items[0].line={fill:'#415BC2',width:2,style:'solid'}
chart.xAxis={axisType:'textAxis',majorGridlines:null,minorGridlines:null,textStyle:{typeface:font.name,fontSize:10}}
chart.yAxis={numberFormatCode:'#,##0',numberFormatSourceLinked:false,textStyle:{typeface:font.name},majorGridlines:{fill:'#F2F2F2',width:1}}
w.recalculate()
const dir='outputs/insightguard',file=dir+'/Performance.xlsx'
await fs.mkdir(dir,{recursive:true})
await (await SpreadsheetFile.exportXlsx(w)).save(file)
const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(file))
for(const [sheetName,range] of [['Monthly','A1:H44'],['Daily','A1:F13']]){
 const blob=await saved.render({sheetName,range,format:'png',scale:1})
 await fs.writeFile('/tmp/ig'+sheetName+'.png',new Uint8Array(await blob.arrayBuffer()))
}
const summary=saved.worksheets.getItem('Monthly'),daily=saved.worksheets.getItem('Daily')
console.log(summary.getRange('B26:H26').values,daily.getRange('B5').formulas)
console.log((await saved.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME|#N/A|#NUM!',options:{useRegex:true,maxResults:3}})).ndjson)
const total=summary.getRange('C7:C26').values.flat().reduce((a,b)=>a+b,0)
if(Math.abs(total-13541712.78)>.01)throw Error('Total mismatch')
for(const n of [1,0]){
 daily.getRange('D7:D37').values=Array.from({length:31},()=>[n])
 saved.recalculate()
 console.log(summary.getRange('D7:E7').values)
}
