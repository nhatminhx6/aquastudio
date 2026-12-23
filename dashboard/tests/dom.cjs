const {test} = require('node:test')
const assert = require('node:assert/strict')
const {count,identify,read} = require('../aquaintel/dom.cjs')
test('Vietnamese and English metrics',()=>{
  for (const [raw,n] of [['1,2 nghìn',1200],['2.5K',2500],['1.234',1234],['0',0],[null,null],['Like',null]]) assert.equal(count(raw),n)
})
test('permalinks exclude comments and foreign groups',()=>{
  global.location = new URL('https://www.facebook.com/groups/demo/')
  const root = {querySelectorAll:()=>['/groups/demo/posts/1/?comment_id=2','/groups/other/posts/2/','/groups/demo/permalink/3/'].map(href=>({href}))}
  assert.equal(identify(root,'demo'),'3')
})
test('missing metrics stay null',()=>{
  const root = {querySelectorAll:()=>[]}
  assert.equal(read(root,0).shares,null)
  assert.deepEqual(read(root,10).comments,[])
})
const {check} = require('../aquaintel/browser.cjs')
test('guest feed works without reading cookies', async()=>{
  const hidden = {filter:()=>hidden,first:()=>hidden,isVisible:async()=>false,count:async()=>0}
  const page = {url:()=> 'https://www.facebook.com/groups/demo/',getByRole:()=>hidden,locator:()=>hidden,getByText:()=>hidden}
  await check(page,true)
  await assert.rejects(check({...page,url:()=> 'https://www.facebook.com/login/'},true),/đăng nhập/)
  await assert.rejects(check({...page,url:()=> 'https://www.facebook.com/checkpoint/'},true),/xác minh/)
})
test('public feed timestamp and reactions on separate lines',()=>{
  const el={innerText:'Wednesday 16 December 2026 at 10:43\n24m\nAll reactions:\n13\n2\nLike',querySelectorAll:()=>[]}
  const post=read(el,10)
  assert.equal(post.published_at,new Date(2026,11,16,10,43).toISOString())
  assert.equal(post.reactions,'13')
  assert.equal(post.comment_count,null)
})
test('guest stops at mandatory login wall',async()=>{
  const prompt={first(){return this},isVisible:async()=>true}
  await assert.rejects(check({url:()=> 'https://www.facebook.com/groups/demo/',getByText:()=>prompt,
    getByRole:()=>({...prompt,isVisible:async()=>false})},true),/đăng nhập/)
})
test('Vietnamese signed-in engagement labels and English equivalents',()=>{
  for(const labels of [['Bày tỏ cảm xúc Thích về bài viết của A, 13 cảm xúc','Bình luận về bài viết của A, 18 bình luận','Chia sẻ bài viết của A, 1 lượt chia sẻ'],['13 reactions','18 comments','1 share']]){
    const root={matches:()=>false,querySelectorAll:q=>q.startsWith('[aria-label],')?labels.map(label=>({closest:()=>null,getAttribute:()=>label})):[]}
    const row=read(root,0)
    assert.deepEqual([row.reactions,row.comment_count,row.shares].map(count),[13,18,1])
  }
})
test('only unambiguous media links on the correct group',()=>{
  global.location=new URL('https://www.facebook.com/groups/demo/')
  const card=(...urls)=>({querySelectorAll:()=>urls.map(href=>({href}))})
  assert.equal(identify(card('/a/videos/pcb.123/67'),'demo'),'123')
  assert.equal(identify(card('/a/videos/pcb.123/67'),'other'),null)
  assert.equal(identify(card('/groups/demo/posts/23','/groups/demo/posts/26'),'demo'),null)
})
test('comments retained if detail empty, deduplicated by ID only',()=>{
  const {mergeComments}=require('../aquaintel/browser.cjs')
  const rows=[{id:'1',text:'giá?'},{id:null,text:'giá?'}]
  assert.deepEqual(mergeComments(rows,[],10),rows)
  assert.deepEqual(mergeComments(rows,[rows[0]],10),rows)
})
test('embedded collector reads a group card and pauses at login',async()=>{
  const fs=require('node:fs')
  const script=fs.readFileSync('aquaintel/dom.cjs','utf8').split('module.exports')[0]+ '\n'+fs.readFileSync('macos/scan.js','utf8')
  const scan=new Function('location','document','window','getComputedStyle','innerHeight','scrollY','seen','group','comments','tries','limit','mode','token','url',script)
  const loc=new URL('https://www.facebook.com/groups/demo/')
  const card={getClientRects:()=>[1],getBoundingClientRect:()=>({top:0,bottom:200}),
    querySelectorAll:q=>q==='a[href]'?[{href:'/groups/demo/posts/123/?comment_id=9'}]:[]}
  const doc={querySelectorAll:()=>[],querySelector:()=>({children:[card]})}
  const result=scan(loc,doc,{scrollBy(){}},()=>({}),800,0,[],'demo',true,{},1)
  assert.equal(result.rows[0].id,'123')
  assert.deepEqual(scan(loc,{...doc,visibilityState:'hidden'},{},()=>({}),800,0,[],'demo',true,{},1),{paused:true})
  loc.pathname='/login/'
  assert.equal(scan(loc).login,true)
})
test('embedded collector descends into feed wrappers and scrolls nested container',()=>{
  const fs=require('node:fs')
  const script=fs.readFileSync('aquaintel/dom.cjs','utf8').split('module.exports')[0]+'\n'+fs.readFileSync('macos/scan.js','utf8')
  const scan=new Function('location','document','window','getComputedStyle','innerHeight','scrollY','seen','group','comments','tries','limit',script)
  const loc=new URL('https://www.facebook.com/groups/demo/')
  const node=(ids,children=[])=>({children,getClientRects:()=>[1],getBoundingClientRect:()=>({top:0,bottom:300}),
    querySelectorAll:q=>q==='a[href]'?ids.map(id=>({href:'/groups/demo/posts/'+id+'/'})):[]})
  const wrapper=node(['101','102'],[node(['101']),node(['102'])])
  const feed={children:[wrapper],scrollHeight:5000,clientHeight:600,scrollTop:0}
  const doc={querySelectorAll:()=>[],querySelector:()=>feed}
  const result=scan(loc,doc,{scrollBy(){throw Error('must scroll feed')}},n=>({overflowY:n===feed?'auto':'visible'}),800,0,[],'demo',true,{},100)
  assert.deepEqual(result.rows.map(r=>r.id),['101','102'])
  assert.equal(result.moved,true)
  assert.equal(feed.scrollTop,510)
})
test('dates written on the post link, with their precision',()=>{
  const at=label=>{
    const link={closest:()=>null,getAttribute:k=>k==='aria-label'?label:null,querySelectorAll:()=>[]}
    return read({matches:()=>false,querySelectorAll:q=>q==='a'?[link]:[]},0)
  }
  const ago=(label,ms,precision)=>{
    const row=at(label)
    assert.ok(Math.abs(Date.now()-ms-Date.parse(row.published_at))<5000,label)
    assert.equal(row.published_precision,precision,label)
  }
  ago('2 giờ',72e5,'hour');ago('5 phút',3e5,'minute');ago('3 ngày',2592e5,'day');ago('1w',6048e5,'week');ago('Vừa xong',0,'minute')
  const now=new Date()
  assert.equal(at('Hôm qua lúc 10:43').published_at,new Date(now.getFullYear(),now.getMonth(),now.getDate()-1,10,43).toISOString())
  for(const label of ['Thứ Ba, 16 Tháng 12, 2025 lúc 10:43','16 December 2025 at 10:43','December 16, 2025 at 10:43 AM']){
    assert.equal(at(label).published_at,new Date(2025,11,16,10,43).toISOString(),label)
    assert.equal(at(label).published_precision,undefined)
  }
  assert.equal(at('16 tháng 12, 2025').published_precision,'day')
  assert.ok(Date.parse(at('31 tháng 12 lúc 9:00').published_at)<Date.now()+864e5)
  for(const label of ['Minh Nhật','10 bình luận','2 giờ chiều nay','45 tháng 13','',null])assert.equal(at(label).published_at,null,label)
})
test('signed-in posts name their date in a hidden label',()=>{
  const link={closest:()=>null,getAttribute:k=>k==='aria-labelledby'?'when':null,querySelectorAll:()=>[]}
  const before=global.document
  const at=text=>{
    global.document={getElementById:id=>id==='when'?{textContent:text}:null}
    return read({matches:()=>false,querySelectorAll:q=>q==='a'?[link]:[]},0)
  }
  try{
    assert.equal(at('24 phút, 24 phút trước, xem bài viết').published_precision,'minute')
    assert.equal(at('16 Tháng 12, 2025 lúc 10:43, xem bài viết').published_at,new Date(2025,11,16,10,43).toISOString())
    assert.equal(at('Minh Nhật, xem tin').published_at,null)
  }finally{global.document=before}
})
test('only sign-in and security dialogs hand the page to the user',()=>{
  const source=require('node:fs').readFileSync('macos/scan.js','utf8')
  const scan=new Function('location','document','getComputedStyle',source.slice(0,source.indexOf('// A hidden page'))+';return {}')
  const dialog=(label,text,has='')=>({getClientRects:()=>[1],getAttribute:()=>label,innerText:text,querySelector:q=>has&&q.includes(has)?{}:null})
  const run=d=>scan({hostname:'www.facebook.com',pathname:'/groups/demo/'},{querySelector:q=>q==='[role=feed]'?{}:null,querySelectorAll:()=>[d]},()=>({visibility:'visible'})).login===true
  assert.equal(run(dialog('Thông báo','Có lần đăng nhập mới vào tài khoản')),false)
  assert.equal(run(dialog(null,'Bài viết của Minh','article')),false)
  assert.equal(run(dialog(null,'Thích · Theo dõi')),false)
  assert.equal(run(dialog(null,'','password')),true)
  assert.equal(run(dialog(null,'','iframe')),true)
  assert.equal(run(dialog(null,'Xác minh bạn không phải là robot')),true)
})
test('hunting waits for the newest post before reading past it',()=>{
 const source=require('node:fs').readFileSync('macos/scan.js','utf8')
 const card=id=>({id,innerText:'x',getClientRects:()=>[1],getBoundingClientRect:()=>({top:0,bottom:9}),children:[],querySelector:q=>/ad-rendering/.test(q)?{}:null,querySelectorAll:()=>[],contains(n){return n===this}})
 const run=(cards,waited,hunt=true)=>{
  const feed={children:cards,parentElement:null,scrollHeight:0,clientHeight:0}
  const doc={visibilityState:'visible',querySelector:q=>q==='[role=feed]'?feed:null,querySelectorAll:()=>[]}
  const scan=new Function('location','document','window','getComputedStyle','innerHeight','scrollY','seen','group','comments','tries','hunt','waited','identify','read','count',source)
  return scan({hostname:'www.facebook.com',pathname:'/groups/g/'},doc,{scrollBy(){},scrollY:0},()=>({}),800,0,[],'g',true,{},hunt,waited,n=>n.id,()=>({text:'x',comments:[]}),()=>null)
 }
 assert.deepEqual(run([card(null),card('2')],0),{waiting:true})
 assert.deepEqual(run([card(null),card('2')],8).observed,['2'])
 assert.deepEqual(run([card('1'),card('2')],0).observed,['1','2'])
 assert.deepEqual(run([card(null),card('2')],0,false).observed,['2'])
})
test('a post without a link is asked for it a few times',()=>{
 const source=require('node:fs').readFileSync('macos/scan.js','utf8')
 const sent=[]
 const link=(href,label)=>({getAttribute:k=>k==='href'?href:label,dispatchEvent:e=>sent.push(label+' '+e.type)})
 const post=(id,links)=>({id,innerText:'x',getClientRects:()=>[1],getBoundingClientRect:()=>({top:0,bottom:9}),children:[],querySelector:()=>({}),querySelectorAll:q=>q==='a[aria-labelledby]'?links:[],contains(n){return n===this}})
 const cards=[post(null,[link('/user/1','name'),link('?__cft__=1','own'),link('?__cft__=2','shared')]),post('7',[link('?__cft__=3','known')])]
 const feed={children:cards,parentElement:null,scrollHeight:0,clientHeight:0}
 const labels={name:'Lan',own:'2 phút, 2 phút trước, xem bài viết',shared:'55 phút, 55 phút trước',known:'1 giờ'}
 const doc={visibilityState:'visible',querySelector:q=>q==='[role=feed]'?feed:null,querySelectorAll:()=>[],getElementById:id=>({textContent:labels[id]})}
 class Event{constructor(type){this.type=type}}
 const world={}
 const scan=new Function('location','document','window','getComputedStyle','innerHeight','scrollY','seen','group','comments','tries','identify','read','count','globalThis','PointerEvent','MouseEvent','FocusEvent',source)
 const run=()=>scan({hostname:'www.facebook.com',pathname:'/groups/g/'},doc,{scrollBy(){},scrollY:0},()=>({}),800,0,[],'g',false,{},n=>n.id,()=>({text:'x',comments:[]}),()=>null,world,Event,Event,Event)
 assert.deepEqual(run(),{waiting:true})
 assert.ok(sent.includes('own mouseover')&&sent.every(s=>s.startsWith('own ')))
 for(let i=0;i<5;i++)assert.deepEqual(run(),{waiting:true})
 // A post that never gives a link must not hold up the rest.
 assert.deepEqual(run().observed,['7'])
 cards[0].id='8'
 assert.deepEqual(run().observed,['8','7'])
})
