const vm=require('vm'),assert=require('assert'),fs=require('fs')
const html=fs.readFileSync('Portfolio.html','utf8')
const code=html.split('<script>')[1].split('</script>')[0]
const nodes={},get=id=>nodes[id]??={value:'',innerHTML:'',reset(){}}
const data={},ctx={window:{scrollTo(){}},document:{getElementById:get},location:{protocol:'file:'},
 localStorage:{getItem:k=>data[k],setItem:(k,v)=>data[k]=v}}
vm.createContext(ctx)
const run=s=>vm.runInContext(s,ctx)
run(code)
assert.equal(run("compute(exampleBook(),'2025-01-06').positions.map(h=>h.status).join(',')"),'EXIT REVIEW,REVIEW,MONITOR')
assert.throws(()=>run("compute({version:1,entries:[{...exampleBook().entries[0],side:'SELL'}]},'2025-01-06')"))
assert.equal(run('doc.entries.length'),0)
async function main(){
 const set=x=>Object.entries(x).forEach(([k,v])=>get(k).value=v)
 set({ticker:'EXAMPLE',day:'2025-01-06',price:'100',qty:'10',fees:0,side:'BUY',budget:100,trail:10,horizon:'LONG',review:'2025-02-10',invalid:'example',thesis:'<img src=x onerror=alert(1)>'})
 const add=()=>get('entry').onsubmit({preventDefault(){}})
 await add()
 assert.equal(run('doc.entries.length'),1)
 assert(get('summary').innerHTML.includes('Incomplete'))
 assert(!get('positions').innerHTML.includes('<img'))
 set({side:'MARK',day:'2025-01-07',price:'89'})
 await add()
 assert(get('positions').innerHTML.includes('EXIT REVIEW'))
 set({side:'SELL',day:'2025-01-08',price:'120',qty:4,fees:4})
 await add()
 assert.equal(run('compute(doc,today()).realized'),76)
 await run('load(true)')
 assert.equal(run('example'),true)
 await run('load(false)')
 assert.equal(run('doc.entries.length'),3)
 assert.equal(run('compute(doc,today()).positions[0].q'),6)
 console.log('Portfolio form, isolation, persistence, threshold, escaping and FIFO checks passed')
}
main().catch(e=>{console.error(e);process.exitCode=1})
const csv=['date,symbol,open,close,volume']
for(let i=1;i<=22;i++)csv.push('2025-01-'+String(i).padStart(2,'0')+',BANYAN,100,'+(i===22?'150,40000':'100,10000'))
ctx.dataText=csv.join('\n')
const inspected=run("inspect(dataText,exampleBook(),'2025-02-01')")
assert(inspected.positions[0].reasons.includes('Rapid rise with unusual volume'))
assert.equal(inspected.positions[1].status,'NO PRICE')
assert.equal(inspected.positions[1].price,null)

// Market data coverage and statistics alone must not turn a quiet close into an alert.
function checkCloses(closes,fields={}){
 const dates=closes.map((_,i)=>'2025-01-'+String(i+2).padStart(2,'0'))
 ctx.book={version:1,entries:[{...run('exampleBook().entries[0]'),...fields}]}
 ctx.end=dates.at(-1)
 ctx.prices=['date,symbol,open,close,volume',...closes.map((c,i)=>[dates[i],'BANYAN',c,c,1000000].join(','))].join('\n')
 const marks=closes.map((price,i)=>({id:String(i),symbol:'BANYAN',side:'MARK',date:dates[i],price}))
 ctx.manualBook={version:1,entries:[...ctx.book.entries,...marks]}
 const manual=run('compute(manualBook,end).positions[0]')
 return [manual,run('inspect(prices,book,end).positions[0]')]
}
const quiet=checkCloses(Array(22).fill(100))
for(const p of quiet){
 assert.equal(p.status,'MONITOR')
 assert.equal(p.reasons.length,0)
}
assert(quiet[1].notes.join(' ').includes('Single CSV source'))
assert.equal(checkCloses(Array(22).fill(100.1))[1].status,'MONITOR')
const earlySpike=run("inspect(dataText.replace('2025-01-01,BANYAN,100,100,10000\\n',''),exampleBook(),'2025-01-22').positions[0]")
assert.equal(earlySpike.status,'REVIEW')
assert(earlySpike.reasons.includes('Rapid rise with unusual volume'))
assert(!earlySpike.reasons.includes('Failed breakout'))
const reversal=checkCloses([...Array(20).fill(100),104,99],{horizon:'LONG'})[1]
assert.equal(reversal.status,'REVIEW')
assert(reversal.reasons.includes('Failed breakout'))
const worked={price:500,quantity:100,budget:2500,horizon:'LONG'}
for(const [close,expected] of [[510,'MONITOR'],[490,'MONITOR'],[480,'REVIEW'],[475,'EXIT REVIEW'],[440,'EXIT REVIEW']]){
 for(const p of checkCloses([close],worked)){
  assert.equal(p.status,expected)
  assert.equal(p.budget_used,Math.max(0,500-close)*4)
 }
}
for(const p of checkCloses([99.97],{price:100.02,budget:.5}))assert.equal(p.status,'EXIT REVIEW')
for(const p of checkCloses([99.95],{price:100,budget:.5}))assert.equal(p.status,'EXIT REVIEW')
for(const p of checkCloses([99.96],{price:100,budget:.5}))assert.equal(p.status,'REVIEW')
for(const p of checkCloses([99.961],{price:100,budget:.5}))assert.equal(p.status,'MONITOR')
for(const p of checkCloses([120,108]))assert.equal(p.status,'EXIT REVIEW')
for(const p of checkCloses([120,108],{horizon:'LONG'}))assert.equal(p.status,'REVIEW')
const swing=checkCloses([...Array(9).fill(100),99])[1]
assert.equal(swing.status,'REVIEW')
assert(swing.reasons.includes('Below 10-session mean'))
const due=run("compute({version:1,entries:[{...exampleBook().entries[0],review:'2025-01-02'}]},'2025-01-03').positions[0]")
assert.equal(due.status,'NO PRICE')
assert(due.reasons.includes('Thesis review due'))
const dueCsv=run("inspect(dataText,{version:1,entries:[{...exampleBook().entries[3],review:'2025-01-02'}]},'2025-01-22').positions[0]")
assert.equal(dueCsv.status,'NO PRICE')
assert(dueCsv.reasons.includes('Thesis review due'))
console.log('Manual and CSV review thresholds, coverage and missing-price reminders passed')
