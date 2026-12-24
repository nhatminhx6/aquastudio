(()=>{
 const $=id=>document.getElementById(id)
 const node=(tag,text='',cls='')=>{const n=document.createElement(tag);n.textContent=text;n.className=cls;return n}
 const money=n=>(n/1000).toLocaleString('vi-VN',{maximumFractionDigits:1})+'k'
 const count=n=>(n/1000).toLocaleString('vi-VN',{maximumFractionDigits:3})
 const today=()=>new Date(Date.now()+7*3600000).toISOString().slice(0,10)
 const date=day=>day.split('-').reverse().join('/')
 const age=day=>Math.round((Date.parse(today())-Date.parse(day))/864e5)
 const form=$('stockForm'),dialog=$('stockDialog'),fields=form.elements
 let data=null,span='month',opened=new Set(),lot=null,busy=false,version=0
 function error(id,text=''){$(id).textContent=text;$(id).hidden=!text}
 async function request(body){
  const seq=++version
  const response=await fetch('/stock',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  const result=await response.json().catch(()=>({}))
  if(!response.ok)throw Error(result.error||'Chưa đọc được kho. Hãy mở lại AquaIntel để tải bản mới.')
  if(seq===version){data=result;error('stockError');draw()}
 }
 const act=body=>request(body).catch(e=>error('stockError',e.message))
 window.openStock=()=>act({action:'list'})
 const within=list=>list.filter(r=>span==='all'||r.day.startsWith(today().slice(0,7)))
 const profit=item=>within(item.results).reduce((n,r)=>n+r.revenue-r.cost,0)
 const key=item=>item.name+'|'+item.unit
 function draw(){
  for(const b of document.querySelectorAll('[data-stock-span]'))b.classList.toggle('picked',b.dataset.stockSpan===span)
  const {products,unmatched}=data,live=products.filter(p=>p.left>0)
  const gain=products.reduce((n,p)=>n+profit(p),0),fees=within(data.fees).reduce((n,r)=>n+r.total,0)
  // Fish and groups of fish cannot be added together, so each unit gets its own number.
  const units=[...new Set(live.map(p=>p.unit))].map(u=>count(live.filter(p=>p.unit===u).reduce((n,p)=>n+p.left,0))+' '+u)
  $('stockLeft').textContent=units.join(' + ')||'0 con'
  $('stockKinds').textContent=live.length+' dòng cá'
  $('stockValue').textContent=money(products.reduce((n,p)=>n+p.value,0))
  $('stockProfit').textContent=money(gain-fees)
  $('stockProfit').className=gain-fees<0?'negative':'positive'
  $('stockProfitNote').textContent='Lãi bán cá '+money(gain)+' · Phí '+money(fees)
  $('stockPeriod').textContent=span==='all'?'Lãi từ trước tới nay':'Lãi tháng này'
  $('stockWarn').hidden=!unmatched.length
  $('stockWarnRows').replaceChildren(...unmatched.map(r=>loose(r,products)))
  const q=$('stockSearch').value.trim().toLocaleLowerCase('vi')
  const list=products.filter(p=>p.name.toLocaleLowerCase('vi').includes(q)&&($('stockAll').checked||p.left>0))
  $('stockEmpty').textContent=list.length?'':q?'Không có dòng cá nào khớp.':products.length?'Đã bán hết. Tick Hiện cả dòng đã hết để xem lại.':'Kho chưa có cá. Bấm Nhập lô mới, hoặc Cá có sẵn nếu anh đã nuôi từ trước.'
  $('stockRows').replaceChildren(...list.map(line))
 }
 // A sale the stock cannot explain. Its money stays out of the profit until it is sorted out.
 function loose(sale,products){
  const row=node('div','','stockLoose'),text=node('div')
  text.append(node('b',sale.name),node('small',date(sale.day)+' · bán '+count(sale.qty)+' '+sale.unit+' · '+(sale.known
   ?'kho lúc đó thiếu '+count(sale.missing)+' '+sale.unit+', kiểm tra lại ngày và số lượng nhập'
   :'chưa có lô nào tên này')))
  row.append(text,node('strong',money(sale.total)))
  const choices=products.filter(p=>p.unit===sale.unit)
  if(!sale.known&&choices.length){
   const pick=node('select')
   pick.setAttribute('aria-label','Trừ '+sale.name+' vào dòng cá')
   pick.append(new Option('Trừ vào dòng…',''),...choices.map(p=>new Option(p.name+' (còn '+count(p.left)+')',p.name)))
   pick.onchange=()=>pick.value&&act({action:'assign',id:sale.id,revision:sale.revision,name:pick.value})
   row.append(pick)
  }
  return row
 }
 function removal(entry,label){
  const b=node('button','Xóa')
  b.setAttribute('aria-label','Xóa '+label)
  b.onclick=()=>{
   if(b.textContent==='Xóa')b.textContent='Xác nhận xóa'
   else act({action:'remove',id:entry.id,revision:entry.revision})
  }
  return b
 }
 function line(item){
  const box=node('details','','stockItem'),head=node('summary'),name=node('div')
  box.open=opened.has(key(item))
  box.ontoggle=()=>opened[box.open?'add':'delete'](key(item))
  const oldest=item.lots.filter(l=>l.left>0).at(-1),gain=profit(item)
  name.append(node('b',item.name),node('small',oldest?'Lô cũ nhất '+age(oldest.day)+' ngày':'Đã hết'))
  const cell=(value,label,cls='')=>{const c=node('div');c.append(node('b',value,cls),node('small',label));return c}
  head.append(name,cell(count(item.left)+' '+item.unit,'Còn'),
   cell(item.left?money(item.value*1000/item.left):'—','Vốn thật / '+item.unit),
   cell(count(item.sold),'Đã bán'),
   cell(count(item.lost),'Chết '+Math.round(100*item.lost/item.qty)+'%',item.lost?'negative':''),
   cell(money(gain),span==='all'?'Lãi':'Lãi tháng này',gain<0?'negative':gain?'positive':''))
  const body=node('div','','stockLots')
  const sell=node('button','+ Bán '+item.name)
  sell.onclick=()=>window.openEntry('in',item.name,item.unit)
  if(item.left>0)body.append(sell)
  for(const l of item.lots){
   const row=node('div','','stockLot'),text=node('div')
   text.append(node('b',(l.kind==='have'?'Cá có sẵn ':'Lô ')+date(l.day)),
    node('small',[count(l.qty)+' '+item.unit+', vốn '+money(l.cost),l.lost&&'chết '+count(l.lost),l.sold&&'bán '+count(l.sold),'còn '+count(l.left),l.each!==null&&'vốn thật '+money(l.each)+'/'+item.unit,l.note].filter(Boolean).join(' · ')))
   row.append(text)
   if(item.left>0&&l.qty>l.lost){
    const dead=node('button','Ghi hao hụt')
    dead.onclick=()=>open('loss',item,l)
    row.append(dead)
   }
   if(l.kind==='have')row.append(removal(l,'lô cá có sẵn '+date(l.day)))
   body.append(row)
   for(const x of l.losses){
    const loss=node('div','','stockLot stockLoss')
    loss.append(node('small',date(x.day)+' · chết '+count(x.qty)+' '+item.unit+(x.note?' · '+x.note:'')),removal(x,'hao hụt '+date(x.day)))
    body.append(loss)
   }
  }
  box.append(head,body)
  return box
 }
 function open(kind,item,l){
  form.reset();error('stockFormError');lot=l||null
  const have=kind==='have'
  $('stockFormTitle').textContent=have?'Cá có sẵn':'Ghi hao hụt · '+item.name
  $('stockFormHint').textContent=have?'Cá anh đã nuôi trước khi dùng Kho cá. Không ghi vào tiền chi.':'Lô '+date(l.day)+', đã nhập '+count(l.qty)+' '+item.unit+'. Vốn của con chết được chia đều cho con còn sống.'
  $('stockHave').hidden=$('stockHave').disabled=!have
  fields.day.max=fields.day.value=today()
  fields.day.min=have?'':l.day
  fields.note.placeholder=have?'Nguồn cá hoặc ghi chú khác':'VD. Sốc nước, nấm, vận chuyển'
  dialog.showModal()
  fields[have?'fish':'qty'].focus()
 }
 $('stockHaveOpen').onclick=()=>open('have')
 $('stockBuy').onclick=()=>window.openEntry('out')
 $('stockCancel').onclick=()=>dialog.close()
 form.onsubmit=async e=>{
  e.preventDefault()
  if(busy)return
  const body={qty:fields.qty.value,day:fields.day.value,note:fields.note.value}
  if(lot)Object.assign(body,{action:'loss',lot:lot.uid})
  else{
   // Typed in thousands like the cashbook: 1.200 is 1200k and 2,5 is 2.500 đồng.
   const typed=fields.cost.value.replace(/[\sk]/gi,'')
   if(!/^(\d+|\d{1,3}(\.\d{3})+)(,\d{1,3})?$/.test(typed))return error('stockFormError','Nhập giá vốn theo nghìn, ví dụ 80 là 80k. Không nhớ thì ghi 0.')
   Object.assign(body,{action:'have',name:fields.fish.value,unit:fields.unit.value,price:Math.round(Number(typed.replaceAll('.','').replace(',','.'))*1000)})
  }
  busy=$('stockSave').disabled=true
  try{await request(body);dialog.close()}
  catch(e){error('stockFormError',e.message)}
  finally{busy=$('stockSave').disabled=false}
 }
 for(const b of document.querySelectorAll('[data-stock-span]'))b.onclick=()=>{span=b.dataset.stockSpan;if(data)draw()}
 $('stockSearch').oninput=$('stockAll').onchange=()=>{if(data)draw()}
 // Buying and selling reuse the cashbook form, which closes after saving.
 $('entryDialog').addEventListener('close',()=>{if(location.hash==='#stock')window.openStock()})
})()
