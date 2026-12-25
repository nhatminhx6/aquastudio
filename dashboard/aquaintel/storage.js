// Tab #storage: what was saved each day, and permanent deletion. aquaintel/storage.py does the work.
;(()=>{
 const e=id=>document.getElementById(id)
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const number=n=>n.toLocaleString('vi-VN')
 const weight=b=>b>=1e9?(b/1e9).toLocaleString('vi-VN',{maximumFractionDigits:1})+' GB':b>=1e6?(b/1e6).toLocaleString('vi-VN',{maximumFractionDigits:1})+' MB':number(Math.max(b?1:0,Math.round(b/1000)))+' KB'
 const labels={fish:'Cá cảnh',mixed:'Cá & mặt hàng khác',plants:'Cây thủy sinh',equipment:'Thiết bị',tanks:'Hồ cá',materials:'Vật liệu',consumables:'Vật tư tiêu hao',invertebrates:'Tôm, tép, ốc',other:'Khác',unknown:'Chưa xác định'}
 const kinds={scan:'Lượt quét',hunt:'Săn tin mới',import:'Bản nhập'}
 const chosen=new Set(),extra=new Set(),opened=new Set()
 let data=null,checked=null
 const ident=p=>JSON.stringify([p.key,p.day])
 const clock=t=>new Date(t).toLocaleTimeString('vi-VN',{hour:'2-digit',minute:'2-digit'})
 const today=()=>new Date(new Date().setHours(0,0,0,0))
 const age=day=>Math.round((today()-new Date(day+'T00:00'))/864e5)
 function title(day){
  const date=new Date(day+'T00:00').toLocaleDateString('vi-VN',{weekday:'long',day:'2-digit',month:'2-digit',year:'numeric'})
  return ({0:'Hôm nay · ',1:'Hôm qua · '}[age(day)]||'')+date
 }
 async function api(body){
  const response=await fetch('/storage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  if(response.status===404)throw Error('Thoát rồi mở lại AquaIntel để dùng phần này.')
  const result=await response.json()
  if(!response.ok)throw Error(result.error||'Không xử lý được yêu cầu.')
  return result
 }
 const visible=()=>data.parts.filter(p=>!e('storeGroup').value||p.group===e('storeGroup').value)
 function box(parts,label){
  const input=node('input'),free=parts.filter(p=>!p.busy),on=free.filter(p=>chosen.has(ident(p))).length
  input.type='checkbox'
  input.setAttribute('aria-label',label)
  input.disabled=!free.length
  input.checked=!!on&&on===free.length
  input.indeterminate=on>0&&on<free.length
  input.onchange=()=>{for(const p of free)input.checked?chosen.add(ident(p)):chosen.delete(ident(p));render()}
  return input
 }
 function render(){
  const totals=e('storeTotals');totals.replaceChildren()
  for(const [value,label] of [[number(data.posts),'Bài đã lưu'],[number(new Set(data.parts.map(p=>p.key)).size),'Lượt quét'],[number(data.days.length),'Ngày có dữ liệu'],[weight(data.total),'Dung lượng']]){
   const tile=node('div');tile.append(node('b',value),node('span',label));totals.append(tile)
  }
  const group=e('storeGroup'),picked=group.value
  group.replaceChildren(new Option('Mọi nhóm',''),...[...new Set(data.parts.map(p=>p.group))].map(g=>new Option(groupLabel(g),g)))
  group.value=[...group.options].some(o=>o.value===picked)?picked:''
  const shown=visible(),list=e('storeDays');list.replaceChildren()
  for(const day of data.days){
   const parts=shown.filter(p=>p.day===day.day)
   if(!parts.length)continue
   const row=node('div',undefined,'store-day'),head=node('div',undefined,'store-day-head'),info=node('div'),chips=node('div',undefined,'store-chips')
   info.append(node('b',title(day.day)))
   if(group.value)info.append(node('small',number(parts.length)+' lượt · '+weight(parts.reduce((t,p)=>t+p.bytes,0))))
   else{
    info.append(node('small',[number(day.new)+' bài mới',number(day.comments)+' bình luận',number(day.parts)+' lượt',weight(day.bytes)].join(' · ')))
    const facts=[...Object.entries(day.categories).map(([k,n])=>[labels[k]||k,n]),['Tìm mua',day.buying,'deal'],['Rao bán, thanh lý',day.selling,'deal'],['Có giá',day.priced,'deal']]
    for(const [name,n,cls] of facts)if(n)chips.append(node('span',name+' '+number(n),cls))
    info.append(chips)
   }
   const open=opened.has(day.day),more=node('button',open?'Thu gọn':'Xem từng lượt')
   more.type='button';more.setAttribute('aria-expanded',String(open))
   more.onclick=()=>{open?opened.delete(day.day):opened.add(day.day);render()}
   head.append(box(parts,'Chọn '+title(day.day)),info,more)
   row.append(head)
   if(open){
    const runs=node('div',undefined,'store-runs')
    for(const p of parts){
     const line=node('label'),when=clock(p.since)+(clock(p.since)===clock(p.until)?'':'–'+clock(p.until))
     line.append(box([p],kinds[p.kind]+' '+when+' '+groupLabel(p.group)),node('span',when),node('span',kinds[p.kind]+' · '+groupLabel(p.group)),node('span',number(p.posts)+' bài · '+number(p.comments)+' bình luận'),node('span',p.busy?'Đang quét':weight(p.bytes)))
     runs.append(line)
    }
    row.append(runs)
   }
   list.append(row)
  }
  if(!list.children.length)list.append(node('p','Chưa có bài nào được lưu.'))
  const extras=e('storeExtras');extras.replaceChildren()
  if(data.mirrored)extras.append(node('p','Có '+number(data.mirrored)+' bài đồng bộ từ máy khác. Xóa chúng trên máy đã quét.'))
  for(const item of data.extras){
   const line=node('label')
   if(item.removable){
    const input=node('input');input.type='checkbox';input.disabled=!item.count;input.checked=extra.has(item.id)
    input.onchange=()=>{input.checked?extra.add(item.id):extra.delete(item.id);bar()}
    line.append(input)
   }else line.append(node('span'))
   const link=node('a',item.removable?'Mở':'Quản lý trong tab riêng');link.href='#'+item.tab
   line.append(node('b',item.name),node('span',number(item.count)+' mục · '+weight(item.bytes)),link)
   extras.append(line)
  }
  bar()
 }
 const selected=()=>data.parts.filter(p=>chosen.has(ident(p)))
 function bar(){
  const parts=selected()
  e('storeBar').hidden=!parts.length&&!extra.size
  e('storeChosen').textContent='Đã chọn '+[parts.length&&number(parts.length)+' lượt · '+weight(parts.reduce((t,p)=>t+p.bytes,0)),...data.extras.filter(x=>extra.has(x.id)).map(x=>x.name)].filter(Boolean).join(' · ')
 }
 function accept(result){
  data=result
  // Never keep a tick for something that is gone or being written now.
  const free=new Set(data.parts.filter(p=>!p.busy).map(ident))
  for(const key of chosen)if(!free.has(key))chosen.delete(key)
  for(const id of extra)if(!data.extras.find(x=>x.id===id)?.count)extra.delete(id)
  render()
 }
 const request=()=>({parts:selected().map(p=>[p.key,p.day]),extras:[...extra]})
 // The Mac app owns this cache. The web version has no Facebook window, so the row stays hidden.
 async function cache(action){
  const bytes=await window.webkit?.messageHandlers?.facebook?.postMessage({action})
  if(typeof bytes!=='number')return null
  e('storeCache').hidden=false
  e('storeCacheSize').textContent=weight(bytes)
  e('storeCacheClear').disabled=!bytes
  return bytes
 }
 let cached=0
 e('storeCacheClear').onclick=async()=>{
  const button=e('storeCacheClear')
  button.disabled=true;button.textContent='Đang dọn…';e('storeError').textContent='';e('storeDone').textContent=''
  try{
   const left=await cache('clearCache')
   e('storeDone').textContent='Đã dọn '+weight(Math.max(0,cached-left))+' bộ nhớ đệm Facebook.'
   cached=left
  }catch(err){e('storeError').textContent='Chưa dọn được bộ nhớ đệm. '+(err.message||err);button.disabled=false}
  button.textContent='Dọn bộ nhớ đệm'
 }
 async function open(){
  cache('cache').then(n=>{cached=n||0}).catch(()=>{}) // An app built before this button does not know the request.
  e('storeError').textContent='';e('storeDone').textContent=''
  try{accept(await api({action:'list'}))}catch(err){e('storeError').textContent=err.message}
 }
 e('storeGroup').onchange=()=>{chosen.clear();render()}
 e('storeAge').onchange=()=>{
  const value=e('storeAge').value;e('storeAge').value=''
  if(!value||!data)return
  chosen.clear()
  // "Trước hôm nay" is one day back. The others mean strictly older.
  for(const p of visible())if(!p.busy&&(value==='all'||(value==='1'?age(p.day)>=1:age(p.day)>Number(value))))chosen.add(ident(p))
  e('storeDone').textContent=chosen.size?'':'Không có mục nào khớp.'
  render()
 }
 e('storeClear').onclick=()=>{chosen.clear();extra.clear();render()}
 e('storeCancel').onclick=()=>e('storeDialog').close()
 e('storeDelete').onclick=async()=>{
  e('storeError').textContent='';e('storeDone').textContent=''
  try{
   const body=request(),sum=await api({action:'check',...body})
   checked={...body,rows:sum.rows}
   const names=data.extras.filter(x=>extra.has(x.id)).map(x=>x.name.toLowerCase()+' ('+number(x.count)+')')
   const lines=[]
   if(sum.parts){
    lines.push(sum.gone?number(sum.gone)+' bài sẽ mất hẳn khỏi app.':'Không mất bài nào, vì các bài này còn trong lượt khác.')
    if(sum.gone&&sum.posts>sum.gone)lines.push(number(sum.posts-sum.gone)+' bài vẫn còn vì có trong lượt khác.')
   }
   if(names.length)lines.push('Xóa cả '+names.join(', ')+'.')
   if(sum.parts&&data.paired)lines.push('Bản sao trên máy đồng bộ cũng bị xóa ở lần đồng bộ sau.')
   lines.push('Không hoàn tác được.'+(sum.parts?' Bài gốc trên Facebook vẫn còn, quét lại nhóm có thể lưu lại.':''))
   e('storeDialogTitle').textContent=sum.parts?'Xóa '+number(sum.parts)+' lượt, khoảng '+weight(sum.bytes)+'?':'Xóa mục đã chọn?'
   e('storeDialogText').textContent=lines.join('\n')
   e('storeDialogError').textContent=''
   e('storeDialog').showModal()
  }catch(err){e('storeError').textContent=err.message}
 }
 e('storeApply').onclick=async()=>{
  e('storeApply').disabled=true
  try{
   const result=await api({action:'delete',...checked})
   chosen.clear();extra.clear()
   accept(result)
   e('storeDialog').close()
   e('storeDone').textContent='Đã xóa. Kho dữ liệu còn '+weight(result.total)+'.'
   window.storageChanged?.()
  }catch(err){e('storeDialogError').textContent=err.message}
  finally{e('storeApply').disabled=false}
 }
 window.openStorage=open
 if(location.hash==='#storage')open()
})()
