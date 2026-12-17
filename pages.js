"use strict";
// Browser adapter for GitHub Pages. Data files contain no order or buyer identifiers.
window.pagesDemo = (() => {
  const cache = new Map();
  function read(name) {
    if (!cache.has(name)) {
      cache.set(name, fetch("./" + name + ".json").then(response => {
        if (!response.ok) throw Error("Unable to load " + name + ". Please refresh.");
        return response.json();
      }).catch(e => { cache.delete(name); throw e; }));
    }
    return cache.get(name);
  }

  // Two-sided Fisher probabilities conditional on both margins, in log space.
  const logFact = [0];
  function choose(n, k) {
    while (logFact.length <= n) logFact.push(logFact.at(-1) + Math.log(logFact.length));
    return logFact[n] - logFact[k] - logFact[n-k];
  }
  function fisher(n0,n1,N0,N1) {
    const k=n0+n1, total=choose(N0+N1,k);
    const mass=i=>choose(N0,i)+choose(N1,k-i)-total;
    const observed=mass(n0);
    let p=0;
    for(let i=Math.max(0,k-N1);i<=Math.min(k,N0);i++){
      const v=mass(i);
      if(v<=observed+1e-8) p+=Math.exp(v);
    }
    return Math.min(1,p);
  }

  function period(data,lo,hi,dim) {
    const keys=dim.split("+").map(k=>({state:0,kind:1,category:2})[k]);
    let buyers=0, orders=0, cents=0;
    const groups=new Map();
    for(let i=lo;i<=hi;i++) {
      buyers+=meta.days[i].buyers;
      for(const [previous,count] of data.repeat[i]) if(previous>=lo) buyers-=count;
      for(const row of data.groups[i]){
        const name=keys.map(k=>row[k]).join(" / ");
        const group=groups.get(name)||{n:0,cents:0};
        group.cents+=row[3]; group.n+=row[4];
        cents+=row[3]; orders+=row[4];
        groups.set(name,group);
      }
    }
    const gmv=cents/100;
    return [{buyers,orders,gmv,aov:orders?gmv/orders:0,frequency:buyers?orders/buyers:0},groups];
  }

  function compare(data,{start,end,lag,dimension}) {
    const s=meta.days.findIndex(d=>d.date===start), t=meta.days.findIndex(d=>d.date===end);
    const r=s-lag,u=t-lag;
    if(r<0||t<s||lag<=0) throw Error("Choose dates with enough earlier history for comparison.");
    const [a,x]=period(data,r,u,dimension),[b,y]=period(data,s,t,dimension);
    const flags=new Set([...meta.days.slice(r,u+1),...meta.days.slice(s,t+1)].map(d=>d.quality));
    const quality=["Critical","Warning","OK"].find(k=>flags.has(k));
    const shapley={buyers:0,frequency:0,aov:0}, keys=Object.keys(shapley);
    // Symmetric three-factor Shapley weights for zero, one or two predecessors.
    for(const k of keys){
      const [i,j]=keys.filter(q=>q!==k);
      shapley[k]=(b[k]-a[k])*(2*a[i]*a[j]+b[i]*a[j]+a[i]*b[j]+2*b[i]*b[j])/6;
    }
    const scale=b.gmv===a.gmv?a.gmv:(b.gmv-a.gmv)/Math.log(b.gmv/a.gmv);
    const log=a.gmv&&b.gmv?Object.fromEntries(keys.map(k=>[k,scale*Math.log(b[k]/a[k])])):null;
    let within=0,mix=0,reversal=x.size>=2;
    const segments=[...new Set([...x.keys(),...y.keys()])].sort().map(name=>{
      const {n:n0,cents:g}=x.get(name)||{n:0,cents:0};
      const {n:n1,cents:h}=y.get(name)||{n:0,cents:0};
      const w0=n0/(a.orders||1),w1=n1/(b.orders||1);
      const m0=n0?g/100/n0:h/100/n1,m1=n1?h/100/n1:m0;
      within+=(w0+w1)*(m1-m0)/2;
      mix+=(m0+m1)*(w1-w0)/2;
      reversal=reversal&&Math.min(n0,n1)>=5&&(m1-m0)*(b.aov-a.aov)<-1e-10;
      const q=u<s&&a.orders&&b.orders?fisher(n0,n1,a.orders,b.orders):null;
      return {name,n0,n1,w0,w1,m0,m1,q,eligible:n0>=5,change:(h-g)/100,relative:n0>=5&&g?(h-g)/g:null};
    });
    if(segments[0]?.q!=null){
      const ordered=[...segments].sort((i,j)=>i.q-j.q);
      let bound=1;
      for(let i=ordered.length-1;i>=0;i--) {
        bound=Math.min(bound,ordered[i].q*ordered.length/(i+1));
        ordered[i].q=bound;
      }
    }
    const direction=b.gmv<a.gmv?1:-1;
    segments.sort((i,j)=>Number(j.eligible)-Number(i.eligible)||direction*(i.change-j.change));
    return {before:a,after:b,start,end,ref_start:meta.days[r].date,ref_end:meta.days[u].date,
            dimension,quality,shapley,log,segments,within,mix,reversal};
  }

  function verify(c,variant) {
    const a=c.before.gmv,b=c.after.gmv, facts={};
    const period=[c.ref_start,c.ref_end,c.start,c.end];
    function add(id,metric,v,unit,denominator) {
      facts[id]={id,metric,value:+v.toFixed(2),unit,denominator,period,
        direction:v>0?"up":v<0?"down":"flat",relation:"observed"};
    }
    add("G1","GMV change",b-a,"BRL","all item-backed orders");
    if(a) add("G2","GMV growth",100*(b-a)/a,"%","reference GMV");
    for(const [k,v] of Object.entries(c.shapley))
      add("D"+Object.keys(facts).length,k+" allocation",v,"BRL","Shapley");
    const top=c.segments[0];
    if(top?.eligible) add("S1",c.dimension+" / "+top.name,top.change,"BRL","segment GMV change");
    const evidence={source:"DuckDB study aggregates · browser calculation",quality:c.quality,
      before:c.before,after:c.after,facts,share_test:"Fisher exact, BH within dimension",leading:c.segments.slice(0,1)};
    const proposal=JSON.parse(JSON.stringify(Object.values(facts)));
    const first=proposal[0];
    if(variant==="number") first.value+=7;
    if(variant==="direction") first.direction=first.direction==="up"?"down":"up";
    if(variant==="percent") (proposal[1]||first).unit="pp";
    if(variant==="cause") first.relation="caused";
    if(variant==="missing") first.id="unlinked";
    const claims=proposal.map(claim=>({claim,status:JSON.stringify(facts[claim.id])===JSON.stringify(claim)?"Verified":"Rejected"}));
    const result={claims,evidence};
    if(c.quality==="Critical") return {...result,status:"Abstained",text:"Critical data risk. Verify daily item counts and ingestion cutoffs before interpreting this change."};
    if(claims.some(x=>x.status==="Rejected")) return {...result,status:"Rejected",text:"Report withheld. Resolve the highlighted claim against the evidence."};
    const lines=[c.start+" to "+c.end+" vs "+c.ref_start+" to "+c.ref_end];
    if(c.quality==="Warning") lines.push("Validate volume, category coverage and extract completeness before acting.");
    for(const f of proposal) lines.push("["+f.id+"] "+f.metric+" "+(f.value>0?"+":"")+num(f.value,2)+" "+f.unit);
    if(facts.S1) lines.push(top.q==null?"Share test unavailable for overlapping or empty periods.":"[S1] Order-share BH q = "+top.q.toPrecision(3)+". Exploratory only.");
    lines.push("Segment and factor views overlap. Check stock, campaign and tracking logs. Causality remains unresolved.");
    return {...result,status:"Verified",text:lines.join("\n")};
  }

  async function get(path,args) {
    if(path==="history") return read((args.metric||"gmv")+"-"+(args.method||"Seasonal"));
    if(path!=="case") return read(path);
    const data=await read("aggregates");
    if(args.simulated==="yes") return {case:data.simulated};
    const c=compare(data,args);
    return {case:c,report:verify(c,args.corruption)};
  }

  // Keep only combinations that were actually run in the Python benchmark.
  function replay(cases) {
    let matches=cases;
    const controls=[];
    const field=(key,title,names={})=>{
      const values=[...new Set(matches.map(r=>r[key]))];
      state[key]=values.find(v=>String(v)===String(state[key]))??values[0];
      controls.push(options(key,title,values,state[key],names));
      matches=matches.filter(r=>r[key]===state[key]);
    };
    field("scenario","Injection",scenarios);
    if(["category","region"].includes(state.scenario)) field("segment","Target");
    if(state.scenario!=="control") field("magnitude","Magnitude",{0.2:"20%",0.5:"50%",0.8:"80%"});
    field("duration","Days");
    field("start","Start date");
    const r=matches[0];
    $("tools").innerHTML=group(controls.join("")+badge("Seed "+r.seed,"info"));
    return r;
  }
  return {get,replay};
})();
