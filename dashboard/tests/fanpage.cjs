const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs')
const html=fs.readFileSync('aquaintel/ui.html','utf8'),code=fs.readFileSync('aquaintel/fanpage.js','utf8')
const tick=()=>new Promise(resolve=>setImmediate(resolve))
function setup(state){
 class Element{
  constructor(){this.value='';this.children=[];this.textContent='';this.dataset={};this.hidden=false}
  append(...n){this.children.push(...n)}
  replaceChildren(...n){this.children=n}
  setAttribute(k,v){this[k]=v}
  contains(){return false}
  focus(){}
 }
 const nodes=Object.fromEntries([...html.matchAll(/\sid="([^"]+)"/g)].map(m=>[m[1],new Element()]))
 nodes.fpWarn.hidden=true
 const calls=[],window={}
 const fetch=async(url,o)=>{assert.equal(url,'/fanpage');const body=JSON.parse(o.body);calls.push(body)
  if(body.action==='mode')Object.assign(state,{mode:body.mode,only_testers:body.only_testers})
  return {ok:true,json:async()=>state}}
 new Function('document','window','fetch','location','setInterval','clearInterval',code)(
  {getElementById:id=>{assert.ok(nodes[id],id);return nodes[id]},createElement:()=>new Element(),activeElement:null},window,fetch,{hash:'#fanpage'},()=>1,()=>{})
 return {nodes,calls,window}
}
const all=n=>[n,...n.children.flatMap(all)]
const base=()=>({connected:true,page:'P1',name:'Page tập',mode:'draft',only_testers:true,ship:'',address:'',error:'',checked:'',products:[],choices:null,
 items:[{page:'P1',id:'m1',kind:'message',person:'A',name:'Khách',text:'<b>giá?</b>',context:'',created:'2026-12-23T03:00:00+00:00',link:'',state:'draft',reason:'',draft:'Dạ 60k',sent_text:'',tester:0,paused:0}]})
test('Fanpage sends the edited text only after a click',async()=>{
 const {nodes,calls,window}=setup(base())
 window.openFanpage();await tick()
 assert.deepEqual(calls,[{action:'list'}])
 const parts=all(nodes.fpRows),area=parts.find(n=>n.rows===4),send=parts.find(n=>n.textContent==='Gửi')
 assert.equal(area.value,'Dạ 60k')
 area.value='Dạ 65k';area.oninput()
 send.onclick();await tick()
 assert.deepEqual(calls[1],{action:'send',page:'P1',id:'m1',text:'Dạ 65k'})
})
test('Auto mode starts with testers and needs a second click for everyone',async()=>{
 const {nodes,calls,window}=setup(base())
 window.openFanpage();await tick()
 nodes['fpMode-auto'].onclick();await tick()
 assert.deepEqual(calls.at(-1),{action:'mode',mode:'auto',only_testers:true})
 const before=calls.length
 nodes.fpOnly.checked=false;nodes.fpOnly.onchange();await tick()
 assert.equal(calls.length,before)
 assert.equal(nodes.fpWarn.hidden,false)
 nodes.fpEveryone.onclick();await tick()
 assert.deepEqual(calls.at(-1),{action:'mode',mode:'auto',only_testers:false})
})
