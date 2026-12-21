// Offline research mode. No provider calls, persistence or broker access.
let localPanel=null
function required(pass,msg){if(!pass)throw Error(msg)}
function parseBars(text,today){
 const lines=text.trim().replace(/^\uFEFF/,'').split(/\r?\n/),map=new Map()
 required(lines.shift().trim().toLowerCase()==='date,symbol,open,close,volume','Use date,symbol,open,close,volume as the header.')
 required(lines.length<=150000,'Please use at most 150,000 rows.')
 for(let [i,line] of lines.entries()){
  let fields=line.split(',').map(x=>x.trim()),[date,s,o,c,v]=fields
  required(fields.length===5&&/^\d{4}-\d\d-\d\d$/.test(date)&&Number.isFinite(Date.parse(date))&&new Date(date).toISOString().slice(0,10)===date&&date<=today,'Check the session on row '+(i+2))
  required(/^[A-Z0-9][A-Z0-9_.&-]{0,39}$/.test(s)&&[o,c,v].every(x=>/^\d+(\.\d+)?$/.test(x)&&Number.isFinite(+x)&&+x>0&&+x<1e15),'Invalid symbol or value on row '+(i+2))
  if(!map.has(s))map.set(s,new Map())
  required(!map.get(s).has(date),'Duplicate '+s+' '+date)
  map.get(s).set(date,[+o,+c,+v])
 }
 required(map.size>0,'No price data')
 const days=[...map.values().next().value.keys()].sort()
 required(days.length>=65&&days.every((x,i)=>!i||Date.parse(x)-Date.parse(days[i-1])<=604800000),'Need 65 or more sessions without gaps over 7 days.')
 const book={}
 for(let s of [...map.keys()].sort()){
  const rows=map.get(s)
  required(rows.size===days.length&&days.every(d=>rows.has(d)),'Dates do not match for '+s)
  book[s]=days.map(d=>rows.get(d))
 }
 return {days,book}
}
function qualify(b,i,w){
 const c=b[i][1],ma=avg(b.slice(i-49,i+1).map(x=>x[1])),hi=Math.max(...b.slice(i-w,i).map(x=>x[1])),turn=avg(b.slice(i-19,i+1).map(x=>x[1]*x[2]))
 let why=[]
 if(c<=hi)why.push('below or at prior '+w+'-close high')
 if(c<=ma)why.push('weak 50-day trend')
 if(turn<5e7)why.push('thin turnover proxy')
 return {why,turn,trend:c/ma-1}
}
function liteReplay({days,book},cfg){
 const fee=cfg.bps/10000,cap=cfg.capital,slot=.01*cap,held=new Map(),trades=[],curve=[],exposure=[],keys=Object.keys(book).sort()
 let cash=cap,peak=cap,worst=0,paused=false,cancelled=0,unaffordable=0
 for(let j=50;j<days.length;j++){
  for(let [s,[q,entry]] of held){
   const b=book[s],p=b[j][0]
   if(paused||b[j-1][1]<avg(b.slice(j-10,j).map(r=>r[1]))){
    cash+=q*p*(1-fee);held.delete(s);trades.push([days[j],s,'EXIT',q,p,+((p*(1-fee)-entry)*q).toFixed(2)])
   }
  }
  if(!paused&&held.size<4){
   let candidates=[]
   for(let s of keys){
    if(held.has(s))continue
    const b=book[s],r=qualify(b,j-1,cfg.window)
    if(r.why.length)continue
    const q=Math.floor(slot/(b[j-1][1]*(1+fee)))
    if(q)candidates.push({s,q,t:r.trend});else unaffordable++
   }
   for(let {s,q} of candidates.sort((a,b)=>b.t-a.t).slice(0,4-held.size)){
    const p=book[s][j][0],cost=q*p*(1+fee)
    if(cost>Math.min(slot,cash)){cancelled++;continue}
    cash-=cost;held.set(s,[q,p*(1+fee)]);trades.push([days[j],s,'ENTER',q,p,null])
   }
  }
  let nav=cash
  for(let [s,[q]] of held)nav+=q*book[s][j][1]*(1-fee)
  peak=Math.max(peak,nav);worst=Math.min(worst,nav/peak-1);paused=paused||worst<=-cfg.limit/100
  curve.push(+nav.toFixed(2));exposure.push(100*(nav-cash)/nav)
 }
 const exits=trades.filter(r=>r[2]==='EXIT')
 return {nav:curve.at(-1),drawdown_pct:100*worst,paused,curve,trades,cancelled,unaffordable,mean_exposure:avg(exposure),closed:exits.length,win_pct:exits.length?100*exits.filter(r=>r[5]>0).length/exits.length:null,open_positions:Object.fromEntries([...held].map(([s,[q]])=>[s,q]))}
}
function liteSettings(){
 return box('Analyse a local equity CSV','<p>Choose one plain CSV. No upload, account or installation. Data stays in this tab. Use the full package for a second price source, broker feeds, financials and journal.</p><label>Price history<input type=file id=localfile accept=".csv"></label>'+btn('Download header',"download('bars.csv',schemas.bars+'\\n')",'tiny')+' '+btn('Save practice prices','sampleCSV()','tiny')+parameters()+btn('Analyse file','liteRun(false)','go')+' '+btn('Restore practice session','restoreLite()')+'<p>Use unquoted date,symbol,open,close,volume. Provide 65+ aligned completed sessions with YYYY-MM-DD dates and positive numbers. Use consistently adjusted prices. The offline app never clears a single source for paper decisions.</p>')
}
function sampleCSV(){
 let rows=[schemas.bars]
 for(let [s,b] of Object.entries(PRACTICE.book))b.forEach((r,i)=>rows.push([PRACTICE.days[i],s,...r].join(',')))
 download('Practice-bars.csv',rows.join('\n'))
}
function restoreLite(){localPanel=null;show(SNAP,0);$('err').textContent=''}
async function liteRun(same){
 try{
 const cfg=Object.fromEntries(['capital','limit','window','bps'].map(k=>[k,+$(k).value]))
 required(cfg.capital>=1000&&cfg.capital<=1e10&&cfg.limit>0&&cfg.limit<=5&&cfg.bps>0&&cfg.bps<=200&&[10,20,40].includes(cfg.window),'Check the capital, drawdown and fee fields.')
 let panel=localPanel||PRACTICE
 if(!same){
   let f=$('localfile').files[0];required(f&&f.size<=30000000,'Select a CSV under 30 MB.')
   panel=parseBars(await f.text(),new Date(Date.now()+19800000-17*3600000).toISOString().slice(0,10))
 }
 let {days,book}=panel,demo=panel===PRACTICE
 let base=liteReplay(panel,cfg),stress=liteReplay(panel,{...cfg,bps:cfg.bps*2}),blocked=!demo||base.paused||stress.paused
 let watch=Object.entries(book).map(([s,b])=>{
  let r=qualify(b,b.length-1,cfg.window),why=r.why
  if(demo&&SNAP.a.events.some(e=>e[1]==s))why.push('check recent event')
  if(blocked)why.push('review paused')
  return [s,why.length?'HOLD BACK':'REVIEW',r.turn/1e7,100*r.trend,b.length<200?null:100*(b.at(-1)[1]/avg(b.slice(-200).map(x=>x[1]))-1),'—',why.join(', ')||cfg.window+'-close breakout']
 }).sort((a,b)=>(a[1]!='REVIEW')-(b[1]!='REVIEW')||b[3]-a[3])
 const a={...(demo?SNAP.a:{options:[],events:[],facts:{},holdings:{},cases:[],marks:[],sales:[],variance:[],quality:['One price source. Calendar and adjustment basis unverified.'],files:{}}),days,config:cfg,watch,base,stress,blocked,demo,asof:days.at(-1),start:days[50],id:'offline-'+Date.now(),bench:[],folds:[],prices:Object.fromEntries(Object.entries(book).map(([s,b])=>[s,b.map(r=>r[1])]))}
 for(const k of ['council','guard','input_sha256','memos','riskbook','opens','original_screen','comparison','revisions','cutoff','filing_mode','filing_note'])delete a[k]
 if(demo)a.bench=SNAP.a.bench.map(x=>x*cfg.capital/SNAP.a.config.capital)
 localPanel=panel;$('err').textContent='';show({a,halt:false,saved:false,journal:null},8)
 }catch(e){$('err').textContent=e.message;window.scrollTo(0,0)}
}
