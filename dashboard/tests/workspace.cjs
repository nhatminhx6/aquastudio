const {test}=require('node:test')
const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('aquaintel/ui.html','utf8')
const code=html.split('<script>')[1].split('</script>')[0]
test('ten navigation targets and unique controls',()=>{
 const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1])
 assert.equal(ids.length,new Set(ids).size)
 const links=[...html.split('<nav>')[1].split('</nav>')[0].matchAll(/href="#([^"]+)"/g)]
 assert.equal(links.length,10)
 for(const [,target] of links)assert.ok(ids.includes(target))
 for(const [,id] of code.matchAll(/\bel\('([^']+)'\)/g))assert.ok(ids.includes(id),id)
 new Function(code)
})
test('collection tiles map to existing survey flags with optional keywords',()=>{
 const buttons=[...html.matchAll(/data-job="(\w+)"/g)].map(([,job])=>({dataset:{job},setAttribute(k,v){this[k]=v}}))
 const elements={survey:{value:'normal'},priceOnly:{checked:true},priceOptions:{},keywords:{},surveyHint:{}}
 new Function('document','el',code.slice(code.indexOf('function updateFilter'),code.indexOf('async function sync')))({querySelectorAll:()=>buttons},id=>elements[id])
 assert.equal(buttons.length,4)
 for(const b of buttons){
  b.onclick()
  assert.equal(b['aria-pressed'],'true')
  assert.equal(buttons.filter(x=>x['aria-pressed']==='true').length,1)
  const job=b.dataset.job
  assert.equal(elements.keywords.required,false)
  assert.equal(elements.priceOnly.checked,job==='prices')
  assert.equal(elements.survey.value,['prices','all'].includes(job)?'normal':job)
 }
})
test('data workspace uses selected archive instead of forcing the latest run',()=>{
 const history={value:'*'}
 const current=new Function('el','live','archived',code.slice(code.indexOf('function current()'),code.indexOf('function anchor('))+';return current()')
 const live={rows:[{id:'new'}]}, archived=[{id:'old'},{id:'new'}]
 assert.deepEqual(current(()=>history,live,archived),archived)
 history.value=''
 assert.deepEqual(current(()=>history,live,archived),live.rows)
})
test('Data is the entry screen and first nav item',()=>{
 const nav=html.split('<nav>')[1].split('</nav>')[0]
 assert.match(nav,/^<a href="#posts">/)
 const getPage=new Function('location',code.slice(code.indexOf('const titles='),code.indexOf('function matches('))+';return page()')
 assert.equal(getPage({hash:''}),'posts')
 assert.equal(getPage({hash:'#collect'}),'collect')
 assert.equal(getPage({hash:'#overview'}),'overview')
 assert.match(html,/value="30" selected/)
 assert.match(code,/k!==id&&\!\(k==='posts'&&posts\)/)
})
test('focus mode toggles its class and accessible state',()=>{
 const elements={dataFocus:{setAttribute(key,val){this[key]=val}},dataFocusLabel:{}}
 const state=new Set()
 const focus=new Function('document','el',code.slice(code.indexOf('function setDataFocus('),code.indexOf("el('dataFocus').onclick"))+';return setDataFocus')(
  {body:{classList:{toggle(key,on){if(on)state.add(key);else state.delete(key)}}}},id=>elements[id])
 focus(true)
 assert.ok(state.has('data-focus'))
 assert.equal(elements.dataFocus['aria-pressed'],'true')
 focus(false)
 assert.ok(!state.has('data-focus'))
 assert.equal(elements.dataFocus['aria-pressed'],'false')
})
test('category quick filters count every matching post once per category',()=>{
 const categories={fish:'Cá cảnh',equipment:'Thiết bị',unknown:'Chưa xác định'}
 const categoryOf=r=>r.classification?.categories||['unknown']
 const count=new Function('marketCategories','categoryOf',code.slice(code.indexOf('function categoryCountsFor('),code.indexOf('const categoryButtons='))+';return categoryCountsFor')(categories,categoryOf)
 assert.deepEqual(count([{classification:{categories:['fish','equipment','fish']}},{classification:{categories:['fish']}},{}]),{'':3,fish:2,equipment:1,unknown:1})
 const element={value:''}
 let page=-1
 const select=new Function('el','changePage',code.slice(code.indexOf('function selectCategory('),code.indexOf('function categoryCountsFor('))+';return selectCategory')(()=>element,n=>{page=n})
 select('fish')
 assert.equal(element.value,'fish')
 assert.equal(page,0)
 select('')
 assert.equal(element.value,'')
})

test('recurring form restores groups and switches required fields',()=>{
 const fields={}
 const el=id=>fields[id]??={value:''}
 const {showPlan,planFields}=new Function('el','first',code.slice(code.indexOf('function planFields('),code.indexOf('async function sync'))+';return {showPlan,planFields}')(el,true)
 showPlan({schedule:{groups:['abc','123'],minutes:45,enabled:false}})
 assert.equal(el('groupUrls').value,'https://www.facebook.com/groups/abc/\nhttps://www.facebook.com/groups/123/')
 assert.equal(el('minutes').value,45)
 assert.equal(el('url').disabled,true)
 assert.equal(el('groupUrls').required,true)
 el('periodic').checked=false
 planFields()
 assert.equal(el('url').disabled,false)
 assert.equal(el('groupUrls').disabled,true)
})

test('sync controls and explicit client setup',async()=>{
 const script=require('node:fs').readFileSync('aquaintel/sync.js','utf8')
 const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1])
 const fields={}
 for(const [,id] of script.matchAll(/get\('([^']+)'\)/g)){
  assert.ok(ids.includes(id),id)
  fields[id]={replaceChildren(){}}
 }
 const win={},calls=[]
 const fetch=async(url,options)=>{
  assert.equal(url,'/db-sync')
  const body=JSON.parse(options.body)
  calls.push(body)
  return {ok:true,json:async()=>({role:body.role||'off',conflicts:[]})}
 }
 new Function('window','document','fetch',script)(win,{getElementById:id=>fields[id]},fetch)
 await win.openSync()
 assert.ok(fields.peerClient.disabled)
 fields.peerRole.value='client'
 fields.peerForm.oninput()
 assert.equal(fields.peerClient.disabled,false)
 assert.ok(fields.peerRun.hidden)
 fields.peerMinutes.value='15'
 fields.peerHost.value='demo@mini.local'
 fields.peerPath.value='/Users/demo/dashboard'
 fields.peerForm.onsubmit({preventDefault(){}})
 await new Promise(resolve=>setImmediate(resolve))
 assert.equal(calls[1].minutes,15)
 assert.equal(fields.peerRun.hidden,false)
})
