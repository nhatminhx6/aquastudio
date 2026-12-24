const test=require('node:test'),assert=require('node:assert/strict')
const fs=require('node:fs'),vm=require('node:vm')
test('cash cards reflect signed amounts and period selection',async()=>{
 const html=fs.readFileSync('aquaintel/ui.html','utf8')
 const element=()=>({value:'',append(){},replaceChildren(){},insertRow(){return this},insertCell(){return element()},style:{}})
 const elements=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],element()]))
 elements.entryForm.elements={kind:{},category:{},price:{}}
 const window={}
 const data=[['in',1200000],['out',800000],['fee',50000]].map(([kind,total])=>({kind,total,day:'2025-01-10',category:'Cá',milli:1000,price:total,name:'Test',unit:'con',note:''}))
 vm.runInNewContext(fs.readFileSync('aquaintel/ledger.js','utf8'),{window,document:{getElementById:id=>elements[id],querySelectorAll:()=>[],createElement:element},fetch:async()=>({ok:true,json:async()=>data})})
 window.openLedger()
 await new Promise(resolve=>setImmediate(resolve))
 elements.cashMonth.value='2025-01'
 elements.cashMonth.onchange()
 assert.equal(elements.netCash.textContent,'350k')
 assert.equal(elements.cashOut.textContent,'850k')
 assert.deepEqual([elements.outTotal.textContent,elements.inTotal.textContent],['−850k','+1.200k'])
 assert.deepEqual([elements.outCount.textContent,elements.inCount.textContent],['1–2 / 2 giao dịch','1–1 / 1 giao dịch'])
 elements.cashMonth.value='2025-02'
 elements.cashMonth.onchange()
 assert.equal(elements.netCash.textContent,'0k')
})

test('entry dialog switches units, previews quantity times price and simplifies fees',()=>{
 const html=fs.readFileSync('aquaintel/ui.html','utf8')
 const element=()=>({get value(){return this._v||""},set value(v){this._v=String(v)},dataset:{},setAttribute(){},replaceChildren(){},focus(){},reset(){},showModal(){},setCustomValidity(v){this.validationMessage=v}})
 const nodes=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],element()]))
 const fields=nodes.entryForm.elements=Object.fromEntries([...html.matchAll(/name="([^"]+)"/g)].map(m=>[m[1],element()]))
 fields.namedItem=k=>fields[k]
 const adds=['out','in','fee'].map(add=>({dataset:{add}}))
 const food={...element(),dataset:{cat:'Thức ăn'}}
 const document={getElementById:id=>nodes[id],querySelectorAll:q=>({'[data-add]':adds,'[data-cat]':[food]}[q]||[])}
 vm.runInNewContext(fs.readFileSync('aquaintel/ledger.js','utf8'),{window:{},document,Option:function(){}})
 adds[0].onclick()
 assert.equal(fields.unit.value,'con')
 food.onclick()
 assert.equal(fields.unit.value,'gói')
 fields.qty.value='3';fields.price.value='80k';fields.price.oninput();nodes.entryForm.oninput()
 assert.equal(nodes.entryAmount.textContent,'240k')
 for(const [typed,shown,total] of [['80','80','240k'],['1200','1.200','3.600k'],['1.2000','12.000','36.000k'],['2.','2,','6k'],['2,5','2,5','7,5k'],['','','0k']]){
  fields.price.value=typed;fields.price.oninput();nodes.entryForm.oninput()
  assert.deepEqual([fields.price.value,nodes.entryAmount.textContent],[shown,total],typed)
 }
 adds[2].onclick()
 assert.equal(nodes.qtyBox.hidden,true)
 assert.equal(fields.unit.value,'lần')
 adds[1].onclick()
 assert.equal(nodes.qtyBox.hidden,false)
 assert.equal(nodes.entryLabel.textContent,'Thực thu')
})
