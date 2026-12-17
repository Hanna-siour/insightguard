"use strict";
const $=id=>document.getElementById(id);
const esc=x=>String(x??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const num=(x,d=0)=>x==null?"—":x.toLocaleString("en-US",{maximumFractionDigits:d,minimumFractionDigits:d});
const pct=x=>x==null?"—":num(x*100,1)+"%";
const money=(x,d=0)=>x==null?"—":(x<0?"−":"")+"R$"+num(Math.abs(x),d);
const badge=(label,style="")=>`<span class="badge ${style}">${esc(label)}</span>`;
const delta=x=>badge(x==null?"No base":(x>0?"↑ ":x<0?"↓ ":"")+pct(Math.abs(x)),x>0?"positive":x<0?"negative":"");
const pretty=(d,year=false)=>new Date(d+"T00:00:00Z").toLocaleDateString("en-US",{timeZone:"UTC",month:"short",day:"numeric",year:year?"numeric":undefined});
const span=(s,e)=>s===e?pretty(e,true):pretty(s,true)+" – "+pretty(e,true);
const label={gmv:"GMV",orders:"Orders",buyers:"Active buyers",aov:"Avg. order value",frequency:"Orders per buyer",state:"State",category:"Primary category",kind:"Buyer type","state+kind":"State × buyer type","state+category":"State × category"};
const fmt=(k,v)=>["gmv","aov"].includes(k)?money(v,k==="aov"?2:0):num(v,k==="frequency"?3:0);
const row=(a,b)=>`<div class="row">${a}${b}</div>`;
const box=(title,content,extra="")=>`<article>${row("<h2>"+title+"</h2>",extra)}${content}</article>`;
const plot=id=>`<div class="chart" id="${id}"></div>`;
const note=(s,w=false)=>`<div class="note ${w?"warning":""}">${s}</div>`;
const table=(head,body)=>`<div class="scroll"><table><thead><tr>${head.map(h=>`<th>${h}</th>`).join("")}</tr></thead><tbody>${body.map(r=>"<tr>"+r.map(x=>"<td>"+x+"</td>").join("")+"</tr>").join("")}</tbody></table></div>`;
const options=(id,title,items,val,names=label)=>`<label>${title}<select id="${id}">${items.map(k=>`<option value="${esc(k)}" ${String(k)===String(val)?"selected":""}>${esc(names[k]??k)}</option>`).join("")}</select></label>`;
const group=s=>`<div class="group">${s}</div>`;
const facts=pairs=>`<div class="facts">${pairs.map(([a,b])=>row("<span>"+a+"</span>","<b>"+b+"</b>")).join("")}</div>`;
const blue="#5058dc",teal="#12937d",red="#de594f",muted="#8294b7";
const axis={automargin:true,zeroline:false,gridcolor:"#e9edf5",nticks:6,fixedrange:true};
function chart(id,traces,layout={}){
 return Plotly.newPlot(id,traces,{height:255,margin:{t:10,l:12,b:18,r:15},font:{family:"-apple-system, BlinkMacSystemFont, sans-serif",size:11,color:"#61718b"},showlegend:false,xaxis:{...axis,showgrid:false},yaxis:axis,hovermode:"closest",hoverlabel:{bgcolor:"#18263e",font:{color:"white"}},...layout},{displayModeBar:false,responsive:true,displaylogo:false});
}
async function get(path,params={}){
 if(window.pagesDemo) return window.pagesDemo.get(path,params);
 const r=await fetch("/api/"+path+"?"+new URLSearchParams(params));
 if(!r.ok){let err=await r.json().catch(()=>({}));throw Error(err.error||"Unable to load "+path+". Review the local server log.");}
 return r.json();
}
let meta,page,sequence=0,labOutput,downloadReport;
const state={metric:"gmv",method:"Seasonal",threshold:"1",dimension:"state",simulated:"no",corruption:"",scenario:"drop",duration:3,magnitude:50,seed:42,segment:"",lookback:56};
const links=Array.from(document.querySelectorAll("nav a"));
function move(dest){
 if(location.hash==="#"+dest)render();else location.hash=dest;
}
function inspect(d){
 $("from").value=$("to").value=d;
 $("lag").value="7";
 state.simulated="no";
 move("investigation");
}
function spark(days,k){
 const a=days.slice(-28).map(r=>r[k]??0),lo=Math.min(...a),hi=Math.max(...a);
 const pts=a.map((x,i)=>[i*98/Math.max(1,a.length-1),30-27*(x-lo)/(hi-lo||1)].join(",")).join(" ");
 return `<svg aria-hidden="true" class="spark" viewBox="0 0 100 36"><polygon points="0,36 ${pts} 98,36" fill="#eef0ff"/><polyline points="${pts}" fill="none" stroke="${blue}" stroke-width="1.7" stroke-linejoin="round"/></svg>`;
}
function kpis(c,days){
 return '<div class="kpis">'+["gmv","orders","buyers","aov"].map(k=>`<article><div class="label">${label[k]}</div>${row(`<div class="value">${fmt(k,c.after[k])}</div>`,spark(days,k))}${delta(c.before[k]&&c.after[k]!=null?c.after[k]/c.before[k]-1:null)} <span class="muted">vs. ${fmt(k,c.before[k])}</span></article>`).join("")+"</div>";
}
function trend(days,k){
 if(!days.length){$("series").textContent="Insufficient history for this model.";return}
 const hits=days.filter(d=>d.alert);
 const line=(a,key,color,more={})=>({x:a.map(d=>d.date),y:a.map(d=>d[key]),type:"scatter",mode:"lines",line:{width:2,color},hovertemplate:key+" · %{y:,.2f}<extra></extra>",...more});
 chart("series",[
 line(days,"lower","transparent"),line(days,"upper","transparent",{fill:"tonexty",fillcolor:"#e9edff"}),
 line(days,"expected",muted,{line:{width:1.7,dash:"dash",color:muted}}),
 line(days,"observed",blue,{line:{width:2.4,color:blue}}),
 line(hits,"observed",red,{mode:"markers",marker:{size:10,color:red,line:{width:2,color:"white"}},hoverinfo:"skip",hovertemplate:null})
 ],{height:page==="explorer"?330:265,hovermode:"x unified",xaxis:{...axis,type:"date",tickformat:"%b %d",showgrid:false,fixedrange:false,nticks:7},yaxis:{...axis,tickprefix:["gmv","aov"].includes(k)?"R$":"",rangemode:"tozero"}});
 $("series").on("plotly_click",e=>inspect(days.find(d=>d.date===String(e.points[0].x).slice(0,10))?.date||days.at(-1).date));
}
function seriesCard(title,days){
 return box(title,`<div class="legend"><span><b class="line"></b>Observed</span><span><b class="line dash"></b>Expected</span><span><b class="fill"></b>Forecast band</span><span><b class="dot"></b>Alerts</span></div>`+plot("series"),`<span class="muted">${days.length?span(days[0].date,days.at(-1).date):""}</span>`);
}
function events(days,k,short=false){
 let hits=days.filter(d=>d.alert).reverse();
 if(!hits.length)return '<p>No alerts in this window.</p>';
 if(short)hits=hits.slice(0,5);
 return table(short?["Date","GMV","vs. expected","Severity"]:["Investigate","Observed","Expected","Deviation","Lower","Upper","Score","Cutoff","Severity","Quality"],hits.map(d=>[`<button class="link" data-event="${d.date}">${pretty(d.date,true)} ↗</button>`,fmt(k,d.observed),...(short?[]:[fmt(k,d.expected)]),delta(d.relative_change),...(short?[]:[fmt(k,d.lower),fmt(k,d.upper),num(d.score,2),num(d.threshold,2)]),badge(d.severity,d.severity==="High"?"negative":"warning"),...(short?[]:[meta.days.find(x=>x.date===d.date)?.quality])]));
}
function segments(c){
 const top=[...c.segments].sort((a,b)=>Math.abs(b.change)-Math.abs(a.change)).slice(0,6).reverse();
 if(!top.length){$("segments").textContent="No segments.";return}
 chart("segments",[{type:"bar",orientation:"h",y:top.map(d=>esc(d.name).replaceAll("_"," ")),x:top.map(d=>d.change),text:top.map(d=>money(d.change)),textposition:"outside",cliponaxis:false,marker:{color:top.map(d=>d.change<0?red:teal)},hovertemplate:"%{y} · R$%{x:,.2f}<extra></extra>"}],{height:235,bargap:.47,xaxis:{...axis,showticklabels:false,showgrid:false,zeroline:true,zerolinecolor:"#ced6e4"},yaxis:{...axis,showgrid:false,type:"category"},margin:{l:68,r:78,t:5,b:8}});
}
function overview(c,days,h){
 const series=h.slice(-56),d=h.at(-1),has=d?.date===c.end;
 const quality=badge(c.quality==="OK"?"Checks passed":c.quality,c.quality==="OK"?"positive":"warning");
 const alert=has&&d.alert;
 const leader=[...c.segments].sort((a,b)=>Math.abs(b.change)-Math.abs(a.change))[0];
 const summary=c.quality==="Critical"?"Business interpretation paused. Verify missing records and the source cutoff first.":has?`GMV closed ${pct(Math.abs(d.relative_change))} ${d.observed>=d.expected?"above":"below"} the seasonal estimate on ${pretty(c.end)}. ${leader?esc(leader.name)+" had the largest absolute change versus the reference period.":""}`:"The seasonal monitor needs more historical observations.";
 $("content").innerHTML=kpis(c,days)+`<div class="grid wide">${seriesCard("Daily GMV · Seasonal baseline",series)}
 <article class="incident">${row("<h2>Daily brief</h2>",badge(has?(alert?d.severity+" alert":"In range"):"Warm-up",alert?"negative":"info"))}<p>${summary}</p>
 ${facts([["Observed",money(c.after.gmv&&days.at(-1).gmv)],["Expected",has?money(d.expected):"—"],["Forecast deviation",has?money(d.observed-d.expected):"—"],["Data quality",quality]])}
 <button class="primary" data-page="investigation">Investigate change &nbsp; →</button></article></div>
 <div class="grid">${box("Recent alerts",events(series,"gmv",true),'<button class="link" data-page="explorer">Explore all →</button>')}${box("GMV change by state",plot("segments"),'<span class="muted">vs. '+span(c.ref_start,c.ref_end)+'</span>')}</div>`;
 trend(series,"gmv");segments(c);
}
function explorer(h){
 const k=state.metric,m=+state.threshold;
 const days=h.slice(-Number(state.lookback)).map(d=>{
 const cut=d.threshold*m,r=(d.upper-d.expected)*m;
 return {...d,threshold:cut,alert:d.score>cut,lower:Math.max(0,d.expected-r),upper:d.expected+r,severity:d.score>1.5*cut?"High":"Moderate"};
 });
 $("content").innerHTML=seriesCard(label[k]+" · "+state.method,days)+note("Click a point to investigate that day’s GMV. The band scales with the selected cutoff. EWMA alerts use smoothed residuals. Scores are not probabilities.")+box("Alert history",events(days,k),badge(days.filter(d=>d.alert).length+" alerts","info"))+box("Weekday profile",plot("week"),badge("Window averages"));
 trend(days,k);
 const wd=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"];
 chart("week",["observed","expected"].map((key,i)=>({type:"bar",name:key,x:wd,marker:{color:[blue,muted][i]},y:wd.map((_,j)=>{let a=days.filter(d=>(new Date(d.date).getUTCDay()+6)%7===j);return a.length?a.reduce((s,d)=>s+d[key],0)/a.length:null})})),{showlegend:true,legend:{orientation:"h"}});
}
function context(c){
 if(c.start==="B")return note("Simulated baskets · Equal sample sizes in periods A and B. Both groups gain R$10 per order.");
 return note(`${span(c.start,c.end)} &nbsp; vs. &nbsp; ${span(c.ref_start,c.ref_end)} &nbsp; · &nbsp; ${c.quality==="OK"?"Checks passed":c.quality==="Critical"?"Critical data risk. Withhold interpretation and reconcile the source extract.":"Volume or category warning. Verify completeness before acting."}`,c.quality!=="OK");
}
function investigation(c){
 const keys=["buyers","frequency","aov"],values=keys.map(k=>c.shapley[k]),change=c.after.gmv-c.before.gmv;
 const tree=`<div class="tree">GMV &nbsp; = &nbsp; Active buyers <span>×</span> Orders per buyer <span>×</span> Average order value</div>`;
 const panel=table(["Factor","Before","After","Shapley","Log mean"],keys.map(k=>[label[k],fmt(k,c.before[k]),fmt(k,c.after[k]),money(c.shapley[k],2),money(c.log?.[k],2)]));
 const ledger=table(["Group","Orders before","Orders after","GMV change","Growth","Share q","Base"],c.segments.map(r=>[esc(r.name),r.n0,r.n1,money(r.change,2),delta(r.relative),r.q==null?"—":r.q<.001?"<0.001":num(r.q,3),badge(r.eligible?"Eligible":"Small",r.eligible?"":"warning")]));
 $("content").innerHTML=context(c)+tree+`<div class="grid">${box("GMV bridge · Shapley",plot("bridge"),badge(money(change,2),"info"))}${box("Allocation check",panel+'<p class="sub">Rounding aside, each complete column sums to the historical change. Log allocation requires positive GMV. The forecast gap is a separate quantity.</p>'+facts([["Shapley residual",money(change-values.reduce((a,b)=>a+b,0),2)],["Partition residual",money(change-c.segments.reduce((s,x)=>s+x.change,0),2)]]))}</div>`+
 box("Largest absolute contributions · "+label[c.dimension],plot("segments"),'<button class="link" data-page="composition">Inspect mix →</button>')+
 box("Segment evidence",'<p>Ranked in the direction of total change, with groups below five reference orders last. Fisher tests measure shifts in order share. BH correction applies within the displayed partition. Overlap disables tests. Do not add alternate partitions.</p>'+ledger+'<details><summary>Metric definitions & SQL</summary><p>Item prices per order exclude freight. Buyer counts use distinct buyer identities. Primary category assigns the entire basket once.</p><pre>'+esc(meta.sql)+'</pre></details>','<button class="link" data-page="analyst">Verify report →</button>');
 chart("bridge",[{type:"waterfall",x:["Reference","Buyers","Frequency","AOV","Current"],measure:["absolute","relative","relative","relative","total"],y:[c.before.gmv,...values,0],text:[c.before.gmv,...values,c.after.gmv].map(v=>money(v)),textposition:"outside",increasing:{marker:{color:teal}},decreasing:{marker:{color:red}},totals:{marker:{color:blue}},connector:{line:{color:muted}}}],{margin:{t:30,l:12,b:22,r:16}});
 segments(c);
}
function composition(c){
 const rows=c.segments.slice().sort((a,b)=>b.n0+b.n1-a.n0-a.n1),top=rows.slice(0,7);
 $("content").innerHTML=context(c)+box("Average order value · "+label[c.dimension],facts([["Total change",money(c.after.aov-c.before.aov,3)],["Within groups",money(c.within,3)],["Order mix",money(c.mix,3)]])+"<p class='sub'>"+(c.reversal?"Every group moved against the aggregate direction. The change in weights more than offset within-group shifts. This is descriptive evidence only.":"Strict reversal requires matching groups, at least five orders in each cell, and every group moving opposite to the aggregate.")+"</p>",badge(c.reversal?"Strict reversal":"No strict reversal",c.reversal?"warning":"info"))+
 `<div class="grid">${box("Order share",plot("weights"))}${box("AOV · BRL",plot("means"))}</div>`+
 box("Full breakdown",table(["Group","Before share","After share","AOV before","AOV after","Change"],rows.map(r=>[esc(r.name),pct(r.w0),pct(r.w1),r.n0?money(r.m0,2):"—",r.n1?money(r.m1,2):"—",r.n1&&r.n0?money(r.m1-r.m0,2):"—"]))+"<p class='sub'>Charts show up to seven largest groups by combined orders. Absent groups carry their observed mean to the other period for decomposition only.</p>");
 for(const [id,key] of [["weights","w"],["means","m"]]){
 const data=key==="m"?[{name:"All",m0:c.before.aov,m1:c.after.aov,n0:c.before.orders,n1:c.after.orders},...top]:top;
 chart(id,[0,1].map(i=>({name:i?"After":"Before",marker:{color:i?blue:"#b8c6e0"},type:"bar",x:data.map(r=>esc(r.name)),y:data.map(r=>key==="w"||r["n"+i]?r[key+i]:null)})),{showlegend:true,legend:{orientation:"h"},yaxis:{...axis,tickformat:key==="w"?".0%":",.0f"}});
 }
}
function analyst(c,r){
 downloadReport=r;
 $("content").innerHTML=context(c)+note("Deterministic reporting · No external language model. Switch variants to test a programmed error against the evidence.")+
 box("Analyst report",'<div class="report">'+esc(r.text)+'</div><br><button id="exportReport" class="primary">Download report & evidence ↓</button>',badge(r.status,r.status==="Verified"?"positive":"negative"))+
 box("Claim verification",table(["ID","Metric","Value","Unit","Direction","Relation","Result"],r.claims.map(({claim:x,status})=>[esc(x.id),esc(x.metric),num(x.value,2),esc(x.unit),esc(x.direction),esc(x.relation),badge(status,status==="Verified"?"positive":"negative")]))+
 '<details><summary>Inspect structured evidence</summary><pre>'+esc(JSON.stringify(r.evidence,null,2))+'</pre></details>');
 $("exportReport").onclick=()=>save("verified-report",downloadReport);
}
function save(name,obj){
 const a=document.createElement("a");
 a.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:"application/json"}));
 a.download=name+".json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
const scenarios={drop:"Volume drop",gradual:"Gradual decline",shift:"Level shift",spike:"Sales spike",region:"State decline",category:"Category decline",composition:"Buyer mix shift",missing:"Missing data",duplicates:"Duplicates",join:"Join inflation",control:"Unchanged history",multiple:"Multiple shocks"};
async function lab(token){
 if(window.pagesDemo){
   const trials=await get("replays");
   if(token===sequence) showTrial(window.pagesDemo.replay(trials),
     "Benchmark replay · Explore 660 recorded interventions and 10 controls. Each selection loads the actual Python results for that seed. Use the local app for new trials.");
   return;
 }
 const controls=await get("controls");
 if(token!==sequence)return;
 const key={region:"state",category:"category"}[state.scenario];
 const field=(k,title,min,max)=>`<label>${title}<input required type="number" id="${k}" min="${min}" max="${max}" value="${+state[k]}"></label>`;
 $("tools").innerHTML=`<form id="settings" class="group">${options("scenario","Injection",controls.scenarios,state.scenario,scenarios)}${key?options("segment","Target",["",...controls[key]],state.segment,{"":"Top group"}):""}${state.scenario==="control"?"":field("magnitude","Magnitude %",1,100)}${field("duration","Days",1,14)}${field("seed","Seed",0,1000000)}<button class="primary">Run experiment</button></form>`;
 $("settings").onsubmit=e=>{e.preventDefault();render()};
 const {scenario,segment,magnitude,duration,seed}=state;
 const r=await get("lab",{scenario,segment,magnitude,duration,seed});
 if(token!==sequence)return;
 showTrial(r,"Semi-synthetic experiment · A copy of historical orders is modified. The same seed selects the same dates. An alert may also reflect background variation.");
}
function showTrial(r,description){
 labOutput=r;
 $("content").innerHTML=note(description)+
 `<div class="grid">${box("Ground truth · "+scenarios[r.scenario],facts([["Window",span(r.start,r.end)],["Segment",esc(r.segment)],["GMV impact",money(r.impact,2)],["Localization rank",r.rank??"—"],["Pipeline check",r.quality?"Flagged":"Passed"]]),'<button id="exportLab" class="link">Export JSON ↓</button>')}${box("First alert",table(["Method","Alert in window","Delay (days)"],r.results.map(x=>[esc(x.method),badge(x.detected?"Yes":"No",x.detected?"info":""),x.delay??"—"])))}</div>`+
 box("Daily GMV · BRL",plot("experiment"),badge("Simulation","warning"));
 $("exportLab").onclick=()=>save("experiment",labOutput);
 chart("experiment",["original","injected"].map((k,i)=>({x:r.days.map(d=>d.date),y:r.days.map(d=>d[k]),name:i?"Injected":"Original",type:"bar",marker:{color:i?blue:"#b8c6e0"}})),{showlegend:true,legend:{orientation:"h"}});
}
function evaluation(e){
 const s=e.summary;
 $("content").innerHTML=note("Held-out tests · January 1 – August 28, 2018. Synthetic days have labels. Historical windows measure detection of injected changes against an unlabeled background.")+
 box("Historical injections · Event recall",plot("recall")+table(["Method","Recall","Interval","Delay (days)","Incremental","WAPE","Coverage"],s.map(x=>[x.method,pct(x.event_recall),pct(x.ci_low)+" – "+pct(x.ci_high),num(x.delay,2),pct(x.incremental),pct(x.wape),pct(x.coverage)]))+"<p class='sub'>Delay includes detections only. Incremental hits exclude windows already flagged. WAPE and forecast coverage use unmodified history.</p>")+
 box("Fully synthetic days",table(["Method","Precision","Recall","F1","False rate","False per 30 days"],s.map(x=>[x.method,pct(x.precision),pct(x.recall),num(x.f1,3),pct(x.false_rate),num(x.alerts_30d,2)])))+
 box("Target localization",table(["Target","Top 1","Top 3","MRR","Trials","Mean absolute error"],e.localization.map(x=>[x.scenario,pct(x.top1),pct(x.top3),num(x.mrr,3),x.n,money(x.mae_brl)])))+
 box("Sensitivity to alert cutoff",table(["Method","Multiplier","Event recall","Delay (days)","Synthetic false / 30d"],e.sensitivity.map(x=>[x.method,x.multiplier,pct(x.event_recall),num(x.delay,2),num(x.alerts_30d,2)])))+
 box("Component ablation",table(["Variant","WAPE","Coverage","Synthetic F1"],e.ablation.map(x=>[x.method,pct(x.wape),pct(x.coverage),num(x.f1,3)])))+
 box("Largest missed shocks",table(["Method","Start","Type","Impact","Seed"],e.misses.slice(0,8).map(x=>[x.method,x.start,x.scenario,money(x.impact),x.seed])));
 chart("recall",[{type:"bar",x:s.map(x=>x.method),y:s.map(x=>x.event_recall),marker:{color:blue},error_y:{type:"data",symmetric:false,array:s.map(x=>x.ci_high-x.event_recall),arrayminus:s.map(x=>x.event_recall-x.ci_low),color:"#263555"}}],{yaxis:{...axis,tickformat:".0%"}});
}
function methods(){
 $("content").innerHTML=box("From purchase to evidence",`<div class="prose">
 <h3>Data and scope</h3><p><a href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce">Olist Brazilian E-Commerce</a> · CC BY-NC-SA 4.0. DuckDB rolls item prices up to each order before joining customer identities. This is gross merchandise value, excluding freight. Net revenue and conversion require additional data.</p>
 <h3>Does weekday adjustment improve detection?</h3><p>Fixed percentages, rolling Z-scores, median absolute deviation, seasonal forecasts and exponentially weighted scores all use prior days. Seasonal forecasts multiply the trailing median by a robust weekday ratio. Alert cutoffs use historical 95th percentiles and freeze after December 2017. Forecast bands have empirical coverage only.</p>
 <h3>Can we localize the change?</h3><p>Shapley values average the marginal contributions from six factor orders. Log weights multiply each factor’s log ratio by ΔGMV / Δlog(GMV). Both reconcile to the comparison period. Segment sums reconcile within each partition, and order-share tests are exploratory.</p>
 <h3>Could mix reverse the conclusion?</h3><p>ΔAOV = Σ average weight × Δmean + Σ average mean × Δweight. Weights are order shares. Buyer status reflects observed purchase history and can be left censored.</p>
 <h3>Can a verifier catch report errors?</h3><p>Structured claims are checked for exact agreement with allow-listed evidence. The stress tests use programmed errors. There is no live model or measured LLM performance.</p>
 <h3>Reproduction</h3><pre>make setup\\nmake data\\nmake build\\nmake benchmark\\nmake test\\nmake app</pre><p><a href="https://github.com/Hanna-siour/insightguard">View source and methodology on GitHub</a>. The web demo runs on aggregate data and recorded trials. The local version runs new experiments.</p></div>`.replaceAll("\\n","\n"));
}
async function render(){
 const token=++sequence;
 const active=links.find(a=>a.hash===location.hash)||links[0];
 links.forEach(a=>a.classList.toggle("active",a===active));
 page=active.hash.slice(1);
 $("heading").textContent=page==="overview"?"Executive overview":page==="composition"?"Composition & Simpson’s paradox":active.textContent;
 const simulated=page==="composition"&&state.simulated==="yes";
 $("period").hidden=simulated||["lab","evaluation","methods"].includes(page);
 $("from").parentNode.hidden=$("lag").hidden=page==="explorer";
 $("message").textContent="Loading…";$("content").innerHTML="";$("tools").innerHTML="";
 try{
 const start=$("from").value,end=$("to").value;
 const lag=+$("lag").value||1+(Date.parse(end)-Date.parse(start))/86400000;
 const opts=(k,t,a,n)=>options(k,t,a,state[k],n);
 if(page==="lab")await lab(token);
 else if(page==="methods")methods();
 else if(page==="evaluation"){const e=await get("evaluation");if(sequence===token)evaluation(e)}
 else if(page==="explorer"){
 $("tools").innerHTML=group(opts("metric","Metric",["gmv","orders","buyers","aov"])+opts("method","Method",meta.methods)+opts("threshold","Cutoff multiplier",[.5,.75,1,1.25,1.5,2])+opts("lookback","History (days)",[28,56,90,180,365,608]));
 const h=await get("history",{metric:state.metric,method:state.method});if(sequence===token)explorer(h.filter(x=>x.date<=end));
 }else{
 let controls=page==="overview"||simulated?"":opts("dimension","Partition",meta.dimensions);
 if(page==="composition")controls+=opts("simulated","Source",["no","yes"],{no:"Historical",yes:"Simulated"})+'<button id="reversal">Load historical reversal</button>';
 if(page==="analyst")controls+=opts("corruption","Report variant",["","number","direction","percent","cause","missing"],{"":"Original",number:"Wrong amount",direction:"Wrong direction",percent:"Wrong unit",cause:"Causal assertion",missing:"Missing evidence"})+'<button class="primary" id="generate">Generate report</button>';
 if(controls)$("tools").innerHTML=group(controls);
 const [{case:c,report:r},h]=await Promise.all([get("case",{start,end,lag,dimension:page==="overview"?"state":state.dimension,corruption:state.corruption,simulated:simulated?"yes":"no"}),page==="overview"?get("history"):[]]);
 if(token!==sequence)return;
 if(page==="overview")overview(c,meta.days.filter(d=>d.date<=end),h.filter(d=>d.date<=end));
 if(page==="investigation")investigation(c);
 if(page==="composition")composition(c);
 if(page==="analyst")analyst(c,r);
 }
 if(token===sequence)$("message").textContent="";
 }catch(err){if(token===sequence)$("message").textContent=err.message}
}
document.addEventListener("click",e=>{
 const b=e.target.closest("button");
 document.querySelector("aside").classList.toggle("open",b?.id==="menu");
 if(!b)return;
 if(b.dataset.page)move(b.dataset.page);
 if(b.dataset.event)inspect(b.dataset.event);
 if(b.id==="generate")render();
 if(b.id==="reversal"){state.dimension="kind";state.simulated="no";$("from").value="2018-07-13";$("to").value="2018-07-19";$("lag").value="7";render()}
});
document.addEventListener("change",e=>{
 const t=e.target;
 if(t.id in state)state[t.id]=t.value;
 if(t.id==="scenario")state.segment="";
 if(page==="lab"&&!window.pagesDemo&&t.id!=="scenario")return;
 if(t.id==="to"&&($("from").value>t.value||page==="explorer"))$("from").value=t.value;
 if(t.id==="from"&&$("to").value<t.value)$("to").value=t.value;
 render();
});
get("meta").then(x=>{
 meta=x;
 for(const k of ["from","to"]){$(k).min=x.days[0].date;$(k).max=x.days.at(-1).date;$(k).value="2017-11-24"}
 window.addEventListener("hashchange",()=>{scrollTo(0,0);render()});render();
}).catch(e=>$("message").textContent=e.message);
