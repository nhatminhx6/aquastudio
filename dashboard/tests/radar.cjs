const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs')
const html=fs.readFileSync('aquaintel/ui.html','utf8'),code=fs.readFileSync('aquaintel/radar.js','utf8')
test('Radar shows real returned signals and calls update, without sending messages',async()=>{
 class Element {
  constructor(){this.value='';this.children=[];this.textContent=''}
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(){this.children=[]}
  get lastChild(){return this.children.at(-1)}
  setAttribute(k,v){this[k]=v}
 }
 const elements=Object.fromEntries([...html.matchAll(/\sid="([^"]+)"/g)].map(m=>[m[1],new Element()]))
 elements.radarKeywords.value='Fila, Congo'
 const row={id:'a',source:'YouTube',score:80,product:'Fila',intent:'Tìm mua',text:'Cần mua Fila',url:'https://youtube.com/watch?v=abcdefghijk',status:'new',note:'',draft:'Hỏi số lượng'}
 const calls=[],window={}
 const fetch=async(_,opts)=>{calls.push(JSON.parse(opts.body));return {ok:true,json:async()=>({rows:[row]})}}
 new Function('document','window','fetch','confirm',code)({getElementById:id=>elements[id],createElement:()=>new Element()},window,fetch,()=>true)
 window.openRadar()
 await new Promise(resolve=>setImmediate(resolve))
 assert.equal(elements.radarNew.textContent,1)
 assert.equal(elements.radarHot.textContent,1)
 assert.equal(elements.radarRows.children.length,1)
 assert.equal(elements.radarSearch.children.length,6)
 const side=elements.radarRows.children[0].children[1]
 side.children[0].value='contacted'
 side.children[1].value='Đã hỏi size'
 await side.children[2].onclick()
 assert.deepEqual(calls[1],{action:'update',id:'a',status:'contacted',note:'Đã hỏi size'})
 elements.radarSource.value='TikTok';elements.radarSource.oninput()
 assert.equal(elements.radarRows.children.length,0)
})
