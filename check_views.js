// Optional Node unit tests. Render markup without a browser.
const fs=require('fs'),vm=require('vm'),assert=require('assert')
const code=fs.readFileSync('Saarthi-Preview.html','utf8').split('<script>')[1].split('</script>')[0]
const nodes={}
const get=id=>nodes[id]??={value:({contract:0,strategy:'both',fees:0,mode:'demo',q:'why'})[id],innerHTML:''}
const context={window:{scrollTo(){}},document:{getElementById:get,querySelector:get,querySelectorAll:()=>[]}}
vm.createContext(context)
vm.runInContext(code,context)
for(let i=0;i<11;i++){
 vm.runInContext('page('+i+')',context)
 const html=get('article').innerHTML
 assert(html.includes('<h1>')&&!html.includes('NaN')&&!html.includes('undefined'),i)
 for(const m of html.matchAll(/on(?:click|change|input)="([^"]*)"/g))new Function(m[1])
 if(i===4)assert(get('pay').innerHTML.includes('Straddle Greeks'))
}
vm.runInContext('answer(1)',context)
assert(get('answer').textContent.includes('Bear case'))
console.log('11 renderers, event-handler syntax, scenario output and rule response passed')
