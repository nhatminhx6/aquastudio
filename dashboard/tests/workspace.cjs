const {test}=require('node:test')
const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('aquaintel/ui.html','utf8')
const code=html.split('<script>')[1].split('</script>')[0]
test('seven navigation targets and unique controls',()=>{
 const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1])
 assert.equal(ids.length,new Set(ids).size)
 const links=[...html.split('<nav>')[1].split('</nav>')[0].matchAll(/href="#([^"]+)"/g)]
 assert.equal(links.length,7)
 for(const [,target] of links)assert.ok(ids.includes(target))
 for(const [,id] of code.matchAll(/\bel\('([^']+)'\)/g))assert.ok(ids.includes(id),id)
 new Function(code)
})
test('collection tiles map to existing survey flags and required keywords',()=>{
 const buttons=[...html.matchAll(/data-job="(\w+)"/g)].map(([,job])=>({dataset:{job},setAttribute(k,v){this[k]=v}}))
 const elements={survey:{value:'normal'},priceOnly:{checked:true},priceOptions:{},keywords:{},surveyHint:{}}
 new Function('document','el',code.slice(code.indexOf('function updateFilter'),code.indexOf('async function sync')))({querySelectorAll:()=>buttons},id=>elements[id])
 assert.equal(buttons.length,4)
 for(const b of buttons){
  b.onclick()
  assert.equal(b['aria-pressed'],'true')
  assert.equal(buttons.filter(x=>x['aria-pressed']==='true').length,1)
  const job=b.dataset.job
  assert.equal(elements.keywords.required,['prices','demand'].includes(job))
  assert.equal(elements.priceOnly.checked,job==='prices')
  assert.equal(elements.survey.value,['prices','all'].includes(job)?'normal':job)
 }
})
