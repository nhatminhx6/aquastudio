const {test}=require('node:test')
const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('aquaintel/ui.html','utf8')
const code=html.split('<script>')[1].split('</script>')[0]
test('fourteen navigation targets and unique controls',()=>{
 const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1])
 assert.equal(ids.length,new Set(ids).size)
 const links=[...html.split('<nav>')[1].split('</nav>')[0].matchAll(/href="#([^"]+)"/g)]
 assert.equal(links.length,15)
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
 const getPage=new Function('location',code.slice(code.indexOf('const titles='),code.indexOf('function current('))+';return page()')
 assert.equal(getPage({hash:''}),'posts')
 assert.equal(getPage({hash:'#collect'}),'collect')
 assert.equal(getPage({hash:'#overview'}),'overview')
 assert.match(html,/value="30" selected/)
 assert.match(code,/k!==id&&\!\(k==='posts'&&posts\)/)
})
test('menu keeps daily pages on top and opens one group at a time',()=>{
 const nav=html.split('<nav>')[1].split('</nav>')[0]
 const [top,...groups]=nav.split('<div class="nav-group">')
 const targets=part=>[...part.matchAll(/href="#([^"]+)"/g)].map(m=>m[1])
 assert.deepEqual(targets(top),['posts','listener'])
 assert.deepEqual(groups.map(targets),[['seek','supply','radar','fanpage'],['overview','demand','prices'],['cash','stock','video'],['collect','dbSync','storage']])
 const fakes=groups.map(()=>{
  const button={setAttribute(k,v){this[k]=v}},links={hidden:true}
  return {button,links,querySelector:q=>q==='button'?button:links}
 })
 const open=new Function('document',code.slice(code.indexOf('function openGroup('),code.indexOf("document.querySelectorAll('.nav-group>button')"))+';return openGroup')({querySelectorAll:()=>fakes})
 open(fakes[2])
 assert.deepEqual(fakes.map(g=>g.links.hidden),[true,true,false,true])
 assert.equal(fakes[2].button['aria-expanded'],'true')
 open(null)
 assert.ok(fakes.every(g=>g.links.hidden&&g.button['aria-expanded']==='false'))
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
 const {showPlan,planFields}=new Function('el','first','updateFilter','showGroups',code.slice(code.indexOf('function planFields('),code.indexOf('async function sync'))+';return {showPlan,planFields}')(el,true,()=>{el('priceOptions').hidden=false},()=>{})
 showPlan({schedule:{groups:['abc','123'],minutes:45,enabled:false}})
 assert.equal(el('groupUrls').value,'https://www.facebook.com/groups/abc/\nhttps://www.facebook.com/groups/123/')
 assert.equal(el('minutes').value,45)
 assert.equal(el('url').disabled,true)
 // A required field that is hidden would block the form without a word.
 assert.ok(!el('groupUrls').required)
 assert.equal(el('minutes').required,true)
 assert.equal(el('jobModes').hidden,false)
 el('hunt').checked=true
 planFields()
 assert.equal(el('jobModes').hidden,true)
 assert.equal(el('priceOptions').hidden,true)
 assert.equal(el('minutes').min,2)
 assert.equal(el('startLabel').textContent,'Bắt đầu săn tin')
 el('periodic').checked=false
 planFields()
 assert.equal(el('url').disabled,false)
 assert.equal(el('groupUrls').disabled,true)
 assert.equal(el('jobModes').hidden,false)
})

test('groups are listed by name and links are checked when added',()=>{
 const make=()=>({value:'',dataset:{},kids:[],setAttribute(){},append(...k){this.kids.push(...k)},replaceChildren(...k){this.kids=k},dispatchEvent(){}})
 const fields={},el=id=>fields[id]??=make(),links=ids=>ids.map(i=>'https://www.facebook.com/groups/'+i+'/').join('\n')
 const part=code.slice(code.indexOf('let groupNames='),code.indexOf('function planFields('))
 const {showGroups,addGroups}=new Function('el','document','Event',part.replace('let groupNames={}',"let groupNames={a:'Hội cá'}")+';return {showGroups,addGroups}')(el,{createElement:make},class{})
 const names=()=>el('seekGroupsList').kids.map(item=>item.kids[0].textContent)
 el('seekGroups').value=links(['a','12'])
 showGroups('seekGroups')
 assert.deepEqual(names(),['Hội cá','Nhóm 12'])
 el('seekGroupsAdd').value='https://m.facebook.com/groups/new?ref=share https://www.facebook.com/groups/A/'
 addGroups('seekGroups')
 assert.equal(el('seekGroups').value,links(['a','12','new']))
 el('seekGroupsAdd').value='https://example.com/groups/x'
 addGroups('seekGroups')
 assert.equal(el('seekGroupsAdd').value,'https://example.com/groups/x')
 assert.match(el('seekGroupsNote').textContent,/chưa đúng/)
 el('seekGroupsList').kids[0].kids.at(-1).onclick()
 assert.deepEqual(names(),['Nhóm 12','Nhóm new'])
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
test('time and price columns sort and compare like with like',()=>{
 const make=new Function(code.slice(code.indexOf('function timeOf('),code.indexOf('function timeCell('))+';return {priceValue,priceMoves,sorted,set:s=>sorting=s}')
 const t=make()
 assert.deepEqual(['450k','8.6tr','1,5 triệu','80.000đ','120.000','60k/con','2.400','1xx','3 củ'].map(t.priceValue),[450000,8600000,1500000,80000,120000,60000,null,null,3000000])
 const post=(id,day,price,size='7-8')=>({id,published_at:'2026-12-'+day+'T00:00:00Z',offers:[{'Dòng':'Fila',Size:size,'Giá gốc':price,'Nguồn':'Bài'}]})
 const rows=[post('c','20','70k'),post('a','10','60k'),post('b','15','200k','12'),post('d','21','70k/cặp'),{id:'e',seen_at:'2026-12-22T00:00:00Z'}]
 const moves=t.priceMoves(rows)
 assert.deepEqual([...moves.keys()],['c'])
 assert.deepEqual([moves.get('c').from,moves.get('c').value],[60000,70000])
 assert.deepEqual(t.sorted(rows).map(r=>r.id),['e','d','c','b','a'])
 t.set({by:'price',down:false})
 assert.deepEqual(t.sorted(rows).map(r=>r.id),['a','c','d','b','e'])
 assert.doesNotMatch(html,/<th>(Cảm xúc|Tài khoản|Chia sẻ)<\/th>/)
})
test('every UI script parses and every list shows a date',()=>{
 const fs=require('node:fs')
 for(const file of fs.readdirSync('aquaintel').filter(f=>f.endsWith('.js')))new Function(fs.readFileSync('aquaintel/'+file,'utf8'))
 const make=new Function('document',code.slice(code.indexOf('function stamp('),code.indexOf('function detail('))+';return {timeParts,ago}')
 const {timeParts,ago}=make({})
 assert.match(timeParts({published_at:'2026-12-20T03:00:00Z',published_precision:'hour'}).join(' '),/2026 Đăng khoảng \d\d:00$/)
 assert.equal(timeParts({published_at:'2026-12-20T03:00:00Z',published_precision:'day'})[1],'Ngày đăng ước tính')
 assert.equal(timeParts({seen_at:'2026-12-20T03:00:00Z',seen_precision:'day'})[1],'Ngày lưu')
 assert.deepEqual(timeParts({}),['—','Chưa rõ ngày giờ'])
 assert.equal(ago(new Date(Date.now()-3*864e5)),'3 ngày trước')
 for(const list of ['top','preview','dealRows','proof'])assert.match(code,new RegExp("line\\('"+list+"',[^\\n]*timeNode\\("))
 assert.match(fs.readFileSync('aquaintel/listener.js','utf8'),/timeNode\(row\)/)
})
test('newer posts get a hotter color',()=>{
 const js=require('node:fs').readFileSync('aquaintel/listener.js','utf8')
 const heatOf=new Function(js.slice(js.indexOf(' const heats='),js.indexOf(' function show('))+';return heatOf')()
 const at=minutes=>({published_at:new Date(Date.now()-minutes*6e4).toISOString()})
 assert.deepEqual([5,29,45,100,600,3000].map(m=>heatOf(at(m))),['h30','h30','h60','h180','h1440','old'])
 assert.equal(heatOf({seen_at:new Date().toISOString()}),'none')
 for(const [,id] of js.matchAll(/\be\('([^']+)'\)/g))assert.match(html,new RegExp('id="'+id+'"'),id)
})
test('the scan bar tells scanning, resting and idle apart',()=>{
 const scanStatus=new Function(code.slice(code.indexOf('function scanStatus('),code.indexOf('function showScan('))+';return scanStatus')()
 const plan={enabled:true,groups:['a','b','c'],results:[{}],next_at:null}
 assert.deepEqual(scanStatus({active:true,rows:[1,2],options:{hunt:true},schedule:plan}),{title:'Đang săn tin mới',text:'Nhóm 2 / 3 · 2 bài mới'})
 assert.deepEqual(scanStatus({active:true,rows:[1],options:{}}),{title:'Đang thu thập',text:'1 bài'})
 assert.match(scanStatus({active:false,rows:[],schedule:{...plan,next_at:1798000000}}).text,/^Quét lại lúc \d\d:\d\d$/)
 assert.equal(scanStatus({active:false,rows:[],schedule:{...plan,enabled:false}}),null)
})
test('a favourite is kept when saved and undone when the server refuses',async()=>{
 const make=new Function('favorites','fetch','el','changePage','offsetPage','paintFavorites',code.slice(code.indexOf('async function toggleFavorite('),code.indexOf('function detail('))+';return toggleFavorite')
 const summary={textContent:''},sent=[]
 let ok=true
 const kept=new Set(['1'])
 const toggle=make(kept,async(url,o)=>{sent.push([url,JSON.parse(o.body)]);return {ok}},()=>summary,()=>{},0,()=>{})
 await toggle({id:2})
 assert.deepEqual([...kept],['1','2'])
 await toggle({id:'1'})
 assert.deepEqual([...kept],['2'])
 assert.deepEqual(sent,[['/favorite',{id:'2',on:true}],['/favorite',{id:'1',on:false}]])
 ok=false
 await toggle({id:'3'})
 assert.deepEqual([...kept],['2'])
 assert.match(summary.textContent,/Không lưu được/)
 let told=''
 await toggle({id:'3'},()=>{},text=>{told=text})
 assert.match(told,/Không lưu được/)
})
test('hearts from another Mac show up without undoing a click here',()=>{
 let painted=0
 const make=set=>new Function('favorites','changePage','offsetPage','paintFavorites',code.slice(code.indexOf('function takeFavorites('),code.indexOf('// Also used by listener.js'))+';return takeFavorites')(set,()=>{},0,()=>painted++)
 const kept=new Set(['1']),take=make(kept)
 take(['1'],undefined)
 assert.equal(painted,0)
 take(['2','3'],undefined)
 assert.deepEqual([...kept],['2','3'])
 kept.edits=1
 take([],undefined)
 assert.equal(kept.size,2)
 kept.pending=1
 take([],1)
 assert.equal(kept.size,2)
 kept.pending=0
 take([],1)
 assert.equal(kept.size,0)
})
