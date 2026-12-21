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
