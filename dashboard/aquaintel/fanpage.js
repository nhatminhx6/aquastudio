(()=>{
 const e=id=>document.getElementById(id)
 const OPEN=['draft','handoff','failed']
 const labels={draft:['Bản nháp',''],handoff:['Cần anh xem','need'],failed:['Gửi lỗi','bad'],unknown:['Chưa rõ đã gửi','bad'],
  ready:['Chờ gửi',''],sending:['Đang gửi',''],sent:['Đã gửi','good'],answered:['Anh đã trả lời','good'],skipped:['Bỏ qua',''],expired:['Quá hạn','']}
 let data=null,view='open',editing=null,busy=false,timer=null
 const edits={}
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const showError=err=>{e('fpError').textContent=err?err.message||String(err):''}
 const post=async body=>{
  const response=await fetch('/fanpage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  const result=await response.json()
  if(!response.ok)throw Error(result.error||'Không xử lý được yêu cầu.')
  return result
 }
 // User actions run one at a time. Background refresh never interrupts typing.
 async function act(body,after){
  if(busy)return
  busy=true;showError('')
  let failure=null
  try{data=await post(body);after?.()}
  catch(err){failure=err;try{data=await post({action:'list'})}catch{}}
  finally{busy=false}
  render(true)
  if(failure)showError(failure)
 }
 async function refresh(){
  if(busy)return
  try{const next=await post({action:'list'});if(!busy){data=next;render(false)}}
  catch(err){showError(err)}
 }
 const button=(text,run,cls)=>{const b=node('button',text,cls);b.type='button';b.onclick=run;return b}
 const check=(text,on,run)=>{const l=node('label',undefined,'fp-check'),i=node('input');i.type='checkbox';i.checked=on;i.onchange=()=>run(i.checked);l.append(i,node('span',text));return l}
 function itemCard(row){
  const card=node('article',undefined,'fp-item'),tags=node('div',undefined,'fp-tags'),foot=node('div',undefined,'fp-tags')
  const [label,tone]=labels[row.state]||[row.state,'']
  tags.append(node('b',row.name),node('span',row.kind==='comment'?'Bình luận':'Tin nhắn','fp-tag'),node('span',label,'fp-tag '+tone),
   node('small',new Date(row.created).toLocaleString('vi-VN',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})))
  card.append(tags)
  if(row.context)card.append(node('small','Bài viết: '+row.context))
  card.append(node('p',row.text,'fp-said'))
  if(row.reason)card.append(node('small',row.reason))
  if(OPEN.includes(row.state)){
   const area=node('textarea');area.rows=4;area.maxLength=1900;area.value=edits[row.id]??row.draft
   area.placeholder='Viết câu trả lời…';area.setAttribute('aria-label','Câu trả lời cho '+row.name)
   area.oninput=()=>{edits[row.id]=area.value}
   card.append(area)
   const send=button(row.kind==='comment'?'Gửi tin riêng':'Gửi',()=>act({action:'send',page:row.page,id:row.id,text:area.value},()=>{delete edits[row.id]}),'primary')
   foot.append(send)
  }else if(row.sent_text)card.append(node('p',row.sent_text,'fp-reply'))
  if(OPEN.includes(row.state)||row.state==='unknown')foot.append(button('Bỏ qua',()=>act({action:'skip',page:row.page,id:row.id})))
  if(row.link){const a=node('a','Mở trên Facebook ↗');a.href=row.link;a.rel='noopener noreferrer';foot.append(a)}
  const person=change=>act({action:'person',page:row.page,person:row.person,tester:!!row.tester,paused:!!row.paused,...change})
  foot.append(check('Người thử',!!row.tester,v=>person({tester:v})),check('Dừng bot với khách này',!!row.paused,v=>person({paused:v})))
  card.append(foot)
  return card
 }
 function render(force){
  if(!data)return
  e('fpName').textContent=data.connected?data.name:'Chưa kết nối Page'
  e('fpChecked').textContent=!data.connected?'Dán token ở mục Kết nối bên dưới.':data.mode==='off'?'Bot đang tắt, không đọc tin mới.':
   data.checked?'Kiểm tra lần cuối '+new Date(data.checked).toLocaleTimeString('vi-VN'):'Đang kiểm tra lần đầu…'
  e('fpProblem').textContent=data.error
  for(const mode of ['off','draft','auto']){const b=e('fpMode-'+mode);b.setAttribute('aria-pressed',String(data.mode===mode));b.disabled=!data.connected}
  e('fpCheck').disabled=!data.connected||data.mode==='off'
  e('fpDisconnect').hidden=!data.connected
  e('fpTesters').hidden=data.mode!=='auto'
  e('fpOnly').checked=data.only_testers
  if(data.mode!=='auto'||!data.only_testers)e('fpWarn').hidden=true
  const waiting=data.items.filter(r=>[...OPEN,'unknown'].includes(r.state)).length
  e('fpView-open').textContent='Cần xử lý ('+waiting+')'
  for(const k of ['open','sent','all'])e('fpView-'+k).setAttribute('aria-pressed',String(view===k))
  const active=document.activeElement
  if(force||!(active&&e('fpRows').contains?.(active))){
   const rows=data.items.filter(r=>view==='all'||(view==='sent'?['sent','answered'].includes(r.state):[...OPEN,'unknown','ready','sending'].includes(r.state)))
   e('fpRows').replaceChildren(...rows.map(itemCard))
   e('fpEmpty').hidden=rows.length>0
   e('fpEmpty').textContent=data.connected?'Chưa có tin nào ở mục này. Bot chỉ đọc tin và bình luận đến sau lúc kết nối.':'Kết nối Page để bắt đầu.'
  }
  e('fpGoods').replaceChildren(...data.products.map(p=>{
   const tr=node('tr'),last=node('td')
   for(const v of [p.name+(p.aliases?' ('+p.aliases+')':''),p.size||'—',p.price?p.price.toLocaleString('vi-VN')+'đ/'+p.unit:'Chưa có giá',p.stock?'Còn hàng':'Hết hàng'])tr.append(node('td',v))
   last.append(button('Sửa',()=>edit(p)),button('Xóa',()=>act({action:'remove_product',id:p.id})))
   tr.append(last);return tr
  }))
  e('fpGoodsTable').hidden=!data.products.length
  if(!e('fpShop').dataset.ready){e('fpShop').dataset.ready='1';e('fpShip').value=data.ship;e('fpAddress').value=data.address}
  e('fpPickWrap').hidden=!data.choices
  if(data.choices)e('fpPick').replaceChildren(...data.choices.map(p=>{const o=node('option',p.name);o.value=p.id;return o}))
 }
 function edit(p){
  editing=p?.id||null
  for(const k of ['name','aliases','size','note'])e('fpGood-'+k).value=p?.[k]||''
  e('fpGood-price').value=p?.price||'';e('fpGood-unit').value=p?.unit||'con';e('fpGood-stock').checked=p?!!p.stock:true
  e('fpGoodSave').textContent=p?'Lưu mặt hàng':'Thêm mặt hàng';e('fpGoodCancel').hidden=!p
  if(p)e('fpGood-name').focus()
 }
 for(const mode of ['off','draft','auto'])e('fpMode-'+mode).onclick=()=>act({action:'mode',mode,only_testers:true})
 e('fpOnly').onchange=()=>{
  if(e('fpOnly').checked){e('fpWarn').hidden=true;act({action:'mode',mode:'auto',only_testers:true})}
  else{e('fpOnly').checked=true;e('fpWarn').hidden=false}
 }
 e('fpEveryone').onclick=()=>act({action:'mode',mode:'auto',only_testers:false})
 e('fpKeep').onclick=()=>{e('fpWarn').hidden=true}
 e('fpCheck').onclick=()=>act({action:'check'})
 e('fpDisconnect').onclick=()=>act({action:'disconnect'})
 for(const k of ['open','sent','all'])e('fpView-'+k).onclick=()=>{view=k;render(true)}
 e('fpConnect').onsubmit=ev=>{
  ev.preventDefault()
  act({action:'connect',token:e('fpToken').value.trim(),app_id:e('fpApp').value.trim(),app_secret:e('fpSecret').value.trim(),
   page_id:e('fpPickWrap').hidden?'':e('fpPick').value},()=>{if(!data.choices){for(const id of ['fpToken','fpApp','fpSecret'])e(id).value='';e('fpSetup').open=false}})
 }
 e('fpShop').onsubmit=ev=>{ev.preventDefault();act({action:'shop',ship:e('fpShip').value,address:e('fpAddress').value})}
 e('fpGood').onsubmit=ev=>{
  ev.preventDefault()
  const price=e('fpGood-price').value.replace(/[.,\sđ]/g,'')
  if(price&&!/^\d+$/.test(price))return showError('Giá chỉ gồm chữ số, ví dụ 60000.')
  act({action:'product',id:editing,price:Number(price||0),stock:e('fpGood-stock').checked,
   ...Object.fromEntries(['name','aliases','size','unit','note'].map(k=>[k,e('fpGood-'+k).value]))},()=>edit(null))
 }
 e('fpGoodCancel').onclick=()=>edit(null)
 window.openFanpage=()=>{
  refresh().then(()=>{if(data&&!data.connected)e('fpSetup').open=true})
  clearInterval(timer)
  timer=setInterval(()=>{if(location.hash==='#fanpage')refresh();else clearInterval(timer)},10000)
 }
})()
