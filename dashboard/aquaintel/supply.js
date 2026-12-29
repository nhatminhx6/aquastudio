;(()=>{
 const e=id=>document.getElementById(id)
 let data=null,state='',fish='',queue=Promise.resolve(),timer=0
 const drafts=new Map(),notes=new Map(),opened=new Set()
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const button=(text,run,cls)=>{const b=node('button',text,cls);b.type='button';b.onclick=run;return b}
 const link=(text,url)=>{const a=node('a',text);if(/^https?:\/\//.test(url)){a.href=url;a.rel='noopener noreferrer'}return a}
 const states=[['','Chưa hỏi'],['asked','Đã hỏi'],['buying','Đang lấy hàng'],['skip','Bỏ'],['hidden','Đang ẩn']]
 // A choice of the owner counts more than the reasons for hiding.
 const placeOf=s=>s.state||(s.hidden?'hidden':'')
 const money=n=>n.toLocaleString('vi-VN')+' đ'
 async function api(body){
  try{
   const response=await fetch('/supply',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   if([403,404].includes(response.status))throw Error('Thoát rồi mở lại AquaIntel để dùng phần này.')
   const result=await response.json()
   if(!response.ok)throw Error(result.error||'Không xử lý được yêu cầu.')
   e('supplyError').textContent=''
   return result
  }catch(err){e('supplyError').textContent=err.message;return null}
 }
 function call(body){return queue=queue.then(async()=>{
  const result=await api(body)
  if(result){const before=JSON.stringify(data?.suppliers);data=result;runner();if(body.action!=='list')render();else if(before!==JSON.stringify(data.suppliers))fresh()}
  clearTimeout(timer)
  // Keep looking while a search runs, also after one answer was lost.
  if(data?.run.running&&location.hash==='#supply')timer=setTimeout(()=>call({action:'list'}),3000)
  return !!result
 })}
 // New results wait while something is being typed in the list.
 let waiting=false
 function fresh(){waiting=e('supplyRows').contains(document.activeElement)&&/^(?:INPUT|TEXTAREA)$/.test(document.activeElement.tagName);if(!waiting)render()}
 e('supplyRows').addEventListener('focusout',()=>{if(waiting)setTimeout(()=>{if(waiting)fresh()},300)})
 async function copy(text,b){
  const label=b.textContent
  try{await navigator.clipboard.writeText(text)}
  catch{const area=node('textarea');area.value=text;document.body.append(area);area.select();document.execCommand('copy');area.remove()}
  b.textContent='Đã chép';b.disabled=true;setTimeout(()=>{b.textContent=label;b.disabled=false},1500)
 }
 function runner(){
  const run=data.run,keys=data.keys,when=run.finished?new Date(run.finished).toLocaleString('vi-VN',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):''
  e('supplyRunTitle').textContent=run.running?'Đang tìm':when?'Lần tìm gần nhất: '+when:'Chưa tìm lần nào'
  e('supplyRunText').textContent=run.running?(run.stop?'Đang dừng, chờ đọc xong web đang mở…':run.message):[run.message,!keys.maps&&!keys.web?'Chưa có khóa tìm kiếm nên chỉ đọc lại các nơi đã biết.':''].filter(Boolean).join(' ')
  e('supplyRun').textContent=run.running?'Dừng':keys.maps||keys.web?'Tìm mối mới':'Đọc các mối đã biết'
  e('supplyRun').disabled=run.running&&run.stop
  e('supplyProblems').hidden=run.running||!run.problems.length
  e('supplyProblems').replaceChildren(...run.problems.map(p=>node('li',p)))
  const plan=data.plan,off=plan.day===null
  if(document.activeElement!==e('supplyDay'))e('supplyDay').value=off?'':plan.day
  if(document.activeElement!==e('supplyHour'))e('supplyHour').value=plan.hour
  e('supplyHour').disabled=off
  e('supplyPlanText').textContent=off?'Chỉ tìm khi anh bấm nút.':plan.alive?'Chạy trên Mac mini, kể cả khi đóng app.':'Máy chủ nền trên Mac mini chưa chạy nên lịch chưa có tác dụng.'
  document.querySelectorAll('#supply .supply-key').forEach(form=>{form.querySelector('span').textContent=(form.dataset.key==='maps'?'Google Maps':'Brave Search')+(keys[form.dataset.key]?' · đã có khóa':' · chưa có')})
 }
 function goods(s){
  const list=node('ul',undefined,'supply-goods')
  for(const name of new Set(s.goods.map(g=>g.fish))){
   const items=s.goods.filter(g=>g.fish===name),ready=items.filter(g=>g.stock!==false),priced=(ready.length?ready:items).filter(g=>g.price)
   const low=Math.min(...priced.map(g=>g.price)),top=Math.max(...priced.map(g=>g.top||g.price))
   const row=node('li'),box=node('details'),head=node('summary'),inner=node('ul'),key=s.key+name
   head.append(node('span',name),node('b',(priced.length?low===top?money(low):money(low)+' – '+money(top):'không ghi giá')+(ready.length?'':' · hết hàng')))
   inner.append(...items.map(g=>{const li=node('li');li.append(link(g.name,g.url),' · '+(g.price?money(g.price)+(g.top?' – '+money(g.top):''):'không ghi giá')+(g.stock===false?' · hết hàng':''));return li}))
   box.open=opened.has(key);box.ontoggle=()=>{box.open?opened.add(key):opened.delete(key)}
   box.append(head,inner);row.append(box);list.append(row)
  }
  return list
 }
 function card(s){
  const item=node('article',undefined,'supplier'),top=node('div',undefined,'supply-top'),foot=node('div',undefined,'supply-foot'),links=node('div',undefined,'supply-foot')
  top.append(node('h3',s.name),node('span',s.wholesale?'Có bán sỉ':'Cần hỏi có sỉ không','supply-tag'+(s.wholesale?'':' ask')))
  if(!s.state&&data.run.started&&s.first>=data.run.started)top.append(node('span','Mới thấy','supply-tag new'))
  item.append(top)
  if(s.hidden&&!s.state)item.append(node('p','Đang ẩn vì '+s.hidden+'.','supply-quote'))
  for(const phone of s.phones){
   const row=node('div',undefined,'supply-phone'),b=button('Chép số',()=>copy(phone,b))
   row.append(node('b',phone),b)
   if(/^0[35789]\d{8}$/.test(phone))row.append(link('Mở Zalo ↗','https://zalo.me/'+phone))
   item.append(row)
  }
  if(!s.phones.length)item.append(node('p','Chưa thấy số điện thoại.'))
  if(s.goods.length)item.append(goods(s),node('small','Giá niêm yết trên web, không phải giá sỉ.'+(s.left?' Còn '+s.left+' trang cá chưa mở.':'')))
  else if(s.fish.length)item.append(node('p','Có nhắc tới: '+s.fish.join(', ')))
  for(const p of s.proofs)item.append(node('p','“'+p.text+'”','supply-quote'))
  if(s.least)item.append(node('p','Số lượng tối thiểu: '+s.least))
  for(const url of s.sites)links.append(link(new URL(url).hostname.replace(/^www\./,'')+' ↗',url))
  s.pages.forEach(p=>links.append(link((p.name?'Page '+p.name:'Page chưa đọc')+' ↗',p.url)))
  if(s.last_post)links.append(node('small','Bài gần nhất thấy được: '+new Date(s.last_post).toLocaleDateString('vi-VN')))
  item.append(links)
  if(s.state!=='skip'){
   const area=node('textarea');area.value=drafts.get(s.key)??s.message;area.setAttribute('aria-label','Tin hỏi giá soạn sẵn')
   area.oninput=()=>drafts.set(s.key,area.value)
   const b=button('Chép tin hỏi giá',()=>copy(area.value,b),'primary');item.append(area);foot.append(b)
  }
  const noted=()=>notes.get(s.key)??s.note
  const mark=async next=>{if(await call({action:'mark',key:s.key,state:next,note:noted()}))notes.delete(s.key)}
  for(const [value,name] of states)if(value!=='hidden'&&value!==s.state)foot.append(button(value?name:'Đưa về Chưa hỏi',()=>mark(value)))
  const form=node('form',undefined,'supply-note'),input=node('input'),save=node('button','Lưu ghi chú')
  input.maxLength=500;input.value=noted();input.placeholder='Ghi chú, ví dụ giá sỉ họ báo';input.setAttribute('aria-label','Ghi chú')
  input.oninput=()=>notes.set(s.key,input.value)
  form.onsubmit=ev=>{ev.preventDefault();mark(s.state)}
  form.append(input,save);item.append(foot,form)
  return item
 }
 function render(){
  waiting=false
  const all=data.suppliers,kinds=[...new Set(all.flatMap(s=>s.wanted))].sort((a,b)=>a.localeCompare(b,'vi'))
  if(fish&&!kinds.includes(fish))fish=''
  e('supplyFish').replaceChildren(new Option('Tất cả',''),...kinds.map(k=>new Option(k,k)));e('supplyFish').value=fish
  const fits=all.filter(s=>!fish||s.wanted.includes(fish))
  e('supplyStates').replaceChildren(...states.map(([value,name])=>{
   const b=button(name+' · '+fits.filter(s=>placeOf(s)===value).length,()=>{state=value;render()});b.setAttribute('aria-pressed',String(value===state));return b}))
  const shown=fits.filter(s=>placeOf(s)===state)
  e('supplySummary').textContent=!all.length?'Chưa có mối nào. Bấm nút ở trên để bắt đầu.':shown.length?'':'Không có mối nào ở mục này.'
  e('supplyRows').replaceChildren(...shown.map(card))
  const maps=data.maps
  e('supplyMaps').hidden=!maps.length
  e('supplyMaps').querySelector('summary').textContent='Chỉ có trên Google Maps · '+maps.length
  e('supplyMaps').querySelector('ul').replaceChildren(...maps.map(m=>{const li=node('li');li.append(link(m.name||'Không tên',m.link),' · '+(m.phone||'không có số')+' · '+m.address);return li}))
 }
 window.openSupply=()=>call({action:'list'})
 e('supplyFish').onchange=()=>{fish=e('supplyFish').value;render()}
 e('supplyHour').append(...Array.from({length:24},(_,h)=>new Option(h+' giờ',h)))
 e('supplyDay').onchange=e('supplyHour').onchange=()=>{const day=e('supplyDay').value;call({action:'plan',day:day===''?null:+day,hour:+e('supplyHour').value})}
 e('supplyRun').onclick=()=>call({action:data?.run.running?'stop':'run'})
 e('supplyAdd').onsubmit=async ev=>{
  ev.preventDefault()
  const b=e('supplyAddButton');b.disabled=true;b.textContent='Đang thêm…'
  if(await call({action:'add',link:e('supplyLink').value})){e('supplyLink').value='';e('supplySummary').textContent='Đã thêm. Lần tìm tới sẽ đọc kỹ nơi này.'}
  b.disabled=false;b.textContent='Thêm'
 }
 document.querySelectorAll('#supply .supply-key').forEach(form=>{form.onsubmit=async ev=>{
  ev.preventDefault();const input=form.querySelector('input')
  if(await call({action:'key',name:form.dataset.key,value:input.value}))input.value=''
 }})
})()
