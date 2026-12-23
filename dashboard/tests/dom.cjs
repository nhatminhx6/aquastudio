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
