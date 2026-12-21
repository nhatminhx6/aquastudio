(()=>{
 const $=id=>document.getElementById(id)
 const form=$('entryForm'), fields=form.elements, dialog=$('entryDialog')
 const label={in:'Bán hàng',out:'Nhập hàng',fee:'Chi phí'}
 const unit={'Cá':'con','Phụ kiện':'cái','Thức ăn':'gói'}
 const number=n=>n.toLocaleString('vi-VN')
 const money=n=>number(n)+' ₫'
 const today=()=>new Date(Date.now()+7*3600000).toISOString().slice(0,10)
 const node=(tag,text,cls='')=>{const n=document.createElement(tag);n.textContent=text;n.className=cls;return n}
 let rows=[],span='month',index=0,editing=null,saving=false,version=0
 const month=$('cashMonth')
 month.value=today().slice(0,7)
 function error(id,message=''){$(id).textContent=message;$(id).hidden=!message}
 async function request(body){
  const seq=++version
  const response=await fetch('/ledger',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await response.json()
  if(!response.ok)throw Error(data.error||'Không thể cập nhật sổ.')
  if(seq===version){rows=data;error('cashError');draw()}
 }
 window.openLedger=()=>{
  if(!saving)request({action:'list'}).catch(()=>error('cashError','Chưa đọc được sổ. Hãy mở lại AquaIntel để tải bản mới.'))
 }
 const sum=(list,kind)=>list.reduce((n,r)=>n+(r.kind===kind?r.total:0),0)
 function draw(){
  for(const b of document.querySelectorAll('[data-span]'))b.classList.toggle('picked',b.dataset.span===span)
  const prefix=span==='day'?today():span==='all'?'':month.value
  const active=rows.filter(r=>r.day.startsWith(prefix))
  const incoming=sum(active,'in'),stock=sum(active,'out'),fees=sum(active,'fee')
  $('cashIn').textContent=money(incoming)
  $('cashOut').textContent=money(stock+fees)
  $('netCash').textContent=money(incoming-stock-fees)
  $('salesCount').textContent=active.filter(r=>r.kind==='in').length+' giao dịch bán'
  $('costSplit').textContent='Nhập '+money(stock)+' · Phí '+money(fees)
  const chart=$('cashChart')
  chart.replaceChildren()
  const groups=Object.keys(unit).map(cat=>{
   const list=active.filter(r=>r.category===cat)
   return [cat,sum(list,'in'),sum(list,'out')+sum(list,'fee')]
  })
  const max=Math.max(1,...groups.flatMap(g=>g.slice(1)))
  for(const [cat,received,spent] of groups){
   const box=node('div','')
   box.append(node('p',cat))
   for(const [amount,cls] of [[received,''],[spent,'expense']]){
    const line=node('div','','chartValue'),track=node('div','','cashTrack'),bar=node('div','',cls)
    bar.style.width=100*amount/max+'%'
    line.title=(cls?'Chi ':'Thu ')+money(amount)
    track.append(bar);line.append(track,node('span',money(amount)));box.append(line)
   }
   chart.append(box)
  }
  const q=$('cashSearch').value.trim().toLowerCase()
  const list=active.filter(r=>(!$('cashCategory').value||r.category===$('cashCategory').value)&&
   (!$('cashType').value||r.kind===$('cashType').value)&&(r.name+' '+r.note).toLowerCase().includes(q))
  index=Math.max(0,Math.min(index,Math.ceil(list.length/8)-1))
  const body=$('cashRows'),start=index*8
  body.replaceChildren()
  for(const r of list.slice(start,start+8)){
   const tr=body.insertRow()
   tr.insertCell().textContent=r.day.split('-').reverse().join('/')
   tr.insertCell().textContent=label[r.kind]
   tr.insertCell().append(node('b',r.name),node('small',[r.category,r.note].filter(Boolean).join(' · ')))
   tr.insertCell().textContent=number(r.milli/1000)+' '+r.unit
   tr.insertCell().textContent=money(r.price)
   const signed=tr.insertCell()
   signed.className=r.kind==='in'?'positive':'negative'
   signed.textContent=(r.kind==='in'?'+':'−')+money(r.total)
   const edit=node('button','Sửa')
   edit.onclick=()=>open(r.kind,r);tr.insertCell().append(edit)
  }
  $('cashCount').textContent=list.length?(start+1)+'–'+Math.min(start+8,list.length)+' / '+list.length+' giao dịch':
   active.length?'Không có giao dịch khớp bộ lọc.':'Chưa có giao dịch trong kỳ. Chọn Nhập hàng hoặc Bán hàng để bắt đầu.'
  $('cashBack').disabled=!index
  $('cashNext').disabled=start+8>=list.length
 }
 for(const b of document.querySelectorAll('[data-span]'))b.onclick=()=>{
  span=b.dataset.span;month.value=span==='month'?today().slice(0,7):'';index=0;draw()
 }
 month.onchange=()=>{span=month.value===today().slice(0,7)?'month':month.value?'custom':'all';index=0;draw()}
 for(const id of ['cashSearch','cashType','cashCategory'])$(id).oninput=()=>{index=0;draw()}
 $('cashBack').onclick=()=>{index--;draw()}
 $('cashNext').onclick=()=>{index++;draw()}
 const categories=document.querySelectorAll('[data-cat]')
 function suggest(){
  for(const b of categories)b.setAttribute('aria-pressed',String(b.dataset.cat===fields.category.value))
  const choices={'Cá':['con','cặp','đàn'],'Phụ kiện':['cái','bộ','hộp'],'Thức ăn':['gói','hộp','kg','g']}
  $('units').replaceChildren(...choices[fields.category.value].map(v=>new Option(v,v)))
  const names=rows.filter(r=>r.category===fields.category.value&&(r.kind==='fee')===(fields.kind.value==='fee')).map(r=>r.name)
  $('stockNames').replaceChildren(...[...new Set(names)].map(n=>new Option(n,n)))
 }
 function defaults(){
  if(!editing)fields.unit.value=fields.kind.value==='fee'?'lần':unit[fields.category.value]
  suggest()
 }
 function open(kind,r){
  editing=r;form.reset();fields.price.setCustomValidity('');error('entryError')
  fields.category.value=r?.category||'Cá';fields.kind.value=kind;fields.day.max=today();fields.day.value=r?.day||today()
  fields.qty.value=r?r.milli/1000:1
  if(r){
   for(const k of ['name','unit','category','note'])fields[k].value=r[k]
   fields.price.value=number(r.price)
  }else defaults()
  suggest()
  $('changeKind').hidden=!r
  $('entryNotes').open=!!r?.note
  $('entryRemove').hidden=!r
  preview();dialog.showModal();fields.namedItem('name').focus()
 }
 for(const b of document.querySelectorAll('[data-add]'))b.onclick=()=>open(b.dataset.add)
 for(const b of categories)b.onclick=()=>{
  if(fields.category.value===b.dataset.cat)return
  fields.category.value=b.dataset.cat
  defaults();preview()
 }
 fields.kind.onchange=()=>{defaults();preview()}
 $('entryCancel').onclick=()=>dialog.close()
 $('entryClose').onclick=()=>dialog.close()
 dialog.oncancel=e=>{if(saving)e.preventDefault()}
 const price=()=>Number(fields.price.value.replaceAll('.',''))
 function preview(){
  const kind=fields.kind.value,fee=kind==='fee',simple=fee&&!editing
  form.dataset.flow=kind
  $('entryTitle').textContent=editing?'Sửa giao dịch':label[kind]
  $('entryIcon').textContent=kind==='in'?'↙':fee?'−':'↗'
  $('productLabel').textContent=fee?'Khoản chi':'Tên hàng'
  fields.namedItem('name').placeholder=fee?'VD. Vận chuyển':({'Cá':'VD. Congo size 5','Phụ kiện':'VD. Máy lọc','Thức ăn':'VD. Cám 100 g'})[fields.category.value]
  $('qtyBox').hidden=$('unitBox').hidden=simple
  $('priceLabel').textContent=simple?'Số tiền':'Đơn giá'
  $('entrySave').textContent=editing?'Lưu thay đổi':({in:'Lưu bán hàng',out:'Lưu nhập hàng',fee:'Lưu chi phí'})[kind]
  $('entryRemove').textContent='Xóa giao dịch'
  $('entryLabel').textContent=fields.kind.value==='in'?'Thực thu':'Thực chi'
  const total=Number(fields.qty.value.replace(',','.'))*price()
  const valid=Number.isFinite(total)&&total>0&&!fields.price.validationMessage
  $('entryCalc').textContent=valid&&!simple?fields.qty.value+' '+fields.unit.value+' × '+money(price()):''
  $('entryAmount').textContent=valid?money(Math.round(total)):money(0)
 }
 fields.price.oninput=()=>{
  const value=fields.price.value.trim()
  if(!/^(?:[0-9. ]+k?)?$/i.test(value)){
   fields.price.setCustomValidity('Nhập số đồng, ví dụ 120000 hoặc 120k.')
   return
  }
  const raw=value.replace(/\D/g,'')+(/k$/i.test(value)?'000':'')
  if(Number(raw)>1e12){fields.price.setCustomValidity('Đơn giá quá lớn.');return}
  fields.price.setCustomValidity('')
  fields.price.value=raw?number(Number(raw)):''
 }
 form.oninput=preview
 async function save(remove){
  if(saving)return
  const data=Object.fromEntries(new FormData(form))
  data.price=price();data.action=remove?'remove':editing?'update':'create'
  if(editing){data.id=editing.id;data.revision=editing.revision}
  saving=true
  for(const id of ['entrySave','entryRemove','entryClose','entryCancel'])$(id).disabled=true
  try{
   await request(data)
   if(!remove){
    if(!data.day.startsWith(span==='day'?today():span==='all'?'':month.value)){
     month.value=data.day.slice(0,7);span='custom'
    }
    for(const id of ['cashSearch','cashType','cashCategory'])$(id).value=''
    index=0
   }
   draw();dialog.close()
  }catch(e){error('entryError',e.message)}
  finally{saving=false;for(const id of ['entrySave','entryRemove','entryClose','entryCancel'])$(id).disabled=false}
 }
 form.onsubmit=e=>{e.preventDefault();save(false)}
 $('entryRemove').onclick=()=>{
  if($('entryRemove').textContent==='Xác nhận xóa')save(true)
  else $('entryRemove').textContent='Xác nhận xóa'
 }
})()
