// Optional Node unit tests. Render markup without a browser.
const fs=require('fs'),vm=require('vm'),assert=require('assert')
const code=fs.readFileSync('Saarthi-Preview.html','utf8').split('<script>')[1].split('</script>')[0]
const nodes={}
const get=id=>nodes[id]??={value:({contract:0,strategy:'both',fees:0,mode:'demo',q:'why'})[id],innerHTML:''}
const context={window:{scrollTo(){}},document:{getElementById:get,querySelector:get,querySelectorAll:()=>[]}}
vm.createContext(context)
vm.runInContext(code,context)
for(let i=0;i<13;i++){
 vm.runInContext('page('+i+')',context)
 const html=get('article').innerHTML
 assert(html.includes('<h1>')&&!html.includes('NaN')&&!html.includes('undefined'),i)
 for(const m of html.matchAll(/on(?:click|change|input)="([^"]*)"/g))new Function(m[1])
 if(i===4)assert(get('pay').innerHTML.includes('Straddle Greeks'))
}
vm.runInContext('answer(1)',context)
assert(get('answer').textContent.includes('Bear case'))
console.log('13 renderers, event-handler syntax, scenario output and rule response passed')

vm.runInContext("A.council.ARUNA.views[0].source='<unsafe>';choose('ARUNA',1)",context)
const panel=get('article').innerHTML
assert(panel.includes('Chief risk officer') && panel.includes('Market historian'))
assert(panel.includes('&lt;unsafe&gt;') && !panel.includes('<unsafe>'))
vm.runInContext("choose('GROVE',1)",context)
assert(get('article').innerHTML.includes('Unresolved contract'))
console.log('Committee review, company selection and evidence escaping passed')

vm.runInContext("A.memos.ARUNA.counterargument='<unsafe>';choose('ARUNA',11)",context)
assert(get('article').innerHTML.includes('WAIT IN CASH'))
assert(get('article').innerHTML.includes('&lt;unsafe&gt;')&&!get('article').innerHTML.includes('<unsafe>'))
vm.runInContext("choose('HELIO',11)",context)
assert(get('article').innerHTML.includes('THESIS_BROKEN'))
vm.runInContext("page(12);selectSession(3)",context)
assert(get('article').innerHTML.includes('UNFILLED SELL'))
assert(get('replayDetail').innerHTML.includes('6,074.58'))
vm.runInContext("page(7)",context)
assert(get('article').innerHTML.includes('Grid authority'))
assert(get('article').innerHTML.includes('Sell-off loss'))
vm.runInContext("page(4)",context)
assert(get('pay').innerHTML.includes('parity interval'))
console.log('Memo, shared risk, decision ledger and quote diagnostics passed')

// Compare every embedded snapshot to Python, then vary leg selection and fees.
const evaluate=expr=>vm.runInContext(expr,context)
assert(evaluate(`A.options.every(o=>expiryScenarios(o,'both',0).every((r,i)=>
 Math.abs(r.prob-[o.prob_mid,o.prob_ask,o.prob_cost][i])<1e-9))`))
const wide={date:'2025-03-03',expiry:'2025-04-02',strike:980,spot:1000,forward:980,iv_pct:28,
 lot:25,call_mid:31.22123291567975,put_mid:31.22123291567975,premium_mid:62.4424658313595,
 call:36.22123291567975,put:36.22123291567975}
context.wide=wide
const scenarios=(strategy,fee)=>evaluate(`expiryScenarios(wide,'${strategy}',${fee})`)
const [mid,ask,cost]=scenarios('both',25)
assert.equal(mid.debit.toFixed(2),'1561.06')
assert.equal(mid.prob.toFixed(2),'42.68')
assert.equal(ask.debit.toFixed(2),'1811.06')
assert.equal(ask.prob.toFixed(2),'35.63')
assert.equal(cost.debit.toFixed(2),'1836.06')
assert.equal(cost.prob.toFixed(2),'34.96')
assert.equal(scenarios('both',0)[2].prob,ask.prob)
assert.equal(scenarios('call',25)[2].prob.toFixed(2),'30.69')
assert.equal(scenarios('put',25)[2].prob.toFixed(2),'32.92')
assert.equal(scenarios('put',25000)[2].prob,0)
get('fees').value=-1
evaluate('payoff()')
assert(!get('legs').innerHTML)
assert(get('pay').textContent.includes('nonnegative'))
console.log('Midpoint, ask and all-in probabilities agree with Python for the sample and wide spreads')
