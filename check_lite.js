const fs=require('fs'),vm=require('vm'),assert=require('assert')
const code=fs.readFileSync('Saarthi-Lite.html','utf8').split('<script>')[1].split('</script>')[0]
const nodes={},get=id=>nodes[id]??={value:({contract:0,strategy:'both',fees:0,mode:'demo',capital:100000,limit:3,bps:20,window:20})[id],innerHTML:''}
const context={window:{scrollTo(){}},document:{getElementById:get,querySelector:get,querySelectorAll:()=>[]}}
vm.createContext(context)
const run=s=>vm.runInContext(s,context)
run(code)
for(let i=0;i<13;i++){run('page('+i+')');assert(!/undefined|NaN/.test(get('article').innerHTML))}
run('page(10)');assert(get('article').innerHTML.includes('Analyse file'))
assert(run('liteReplay(PRACTICE,A.config).nav===A.base.nav'))
assert.throws(()=>run('parseBars("date,symbol,open,close,volume\\n2025-01-01,<img>,32,30,1","2025-03-01")'))
run('liteRun(true)')
assert(!get('err').textContent,get('err').textContent)
assert(run('A.base.nav===SNAP.a.base.nav'))
assert(run('!A.memos && !A.riskbook && !A.guard && !A.council'))
assert(run('A.base.trades.length===SNAP.a.base.trades.length'))
assert(run('A.stress.nav===SNAP.a.stress.nav'))
console.log('Lite, simulation parity, import rejection and 13 views passed')
if(process.argv[2]){
 const refs=JSON.parse(fs.readFileSync('validation.json','utf8'))
 const rows=['date,symbol,open,close,volume']
 for(const f of fs.readdirSync(process.argv[2]).filter(x=>x.endsWith('.csv'))){
  const s=f.split('_')[1].split('.')[0]
  const data=fs.readFileSync(process.argv[2]+'/'+f,'utf8').trim().split(/\r?\n/),head=data.shift().split(',')
  for(let line of data){
   const a=line.split(',')
   if(a[0]>='2016'&&a[0]<'2022')rows.push([a[0],s,...['Open','Close','Volume'].map(k=>a[head.indexOf(k)])].join(','))
  }
 }
 context.csv=rows.join('\n')
 run("localPanel=parseBars(csv,'2021-12-31');liteRun(true)")
 assert.equal(run('A.demo'),false)
 assert.equal(run('A.blocked'),true)
 for(let [i,key] of ['base','stress'].entries()){
  const b=run('A.'+key),expected=refs.tests.Full[i]
  assert(Math.abs((b.nav/100000-1)*100-expected.net)<.0001)
  for(let k of ['closed','cancelled','unaffordable'])assert.equal(b[k],expected[k])
  console.log(key,b.nav,b.closed)
 }
}
