;(()=>{
 const e=id=>document.getElementById(id)
 let list=[],known=0,busy=false,loadedAt=0
 const drafts=new Map()
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const button=(text,run,cls)=>{const b=node('button',text,cls);b.type='button';b.onclick=run;return b}
 const link=(text,url)=>{const a=node('a',text);a.href=url;a.rel='noopener noreferrer';return a}
 async function api(body){
  try{
   const response=await fetch('/deals',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   if(response.status===404)throw Error('Thoát rồi mở lại AquaIntel để dùng phần này.')
   const result=await response.json()
   if(!response.ok)throw Error(result.error||'Không xử lý được yêu cầu.')
   e('dealError').textContent=''
   return result
  }catch(err){e('dealError').textContent=err.message;return null}
 }
 async function copy(area,b){
  try{await navigator.clipboard.writeText(area.value)}catch{area.select();document.execCommand('copy')}
  b.textContent='Đã chép';setTimeout(()=>{b.textContent='Chép tin nhắn'},1500)
 }
 async function mark(deal,state){
  const result=await api({action:'mark',id:deal.id,state})
  if(result){list=result.deals;render()}
 }
 const price=m=>m.price?m.price+(m.each?' · '+m.each.toLocaleString('vi-VN')+' đ/'+m.unit:''):'chưa ghi giá'
 function match(m){
  const row=node('li'),top=node('div')
  if(m.own){
   top.append(node('b',m.name),node('span','Kho của anh · còn '+m.left.toLocaleString('vi-VN')+' con'+(m.cost?' · vốn '+m.cost.toLocaleString('vi-VN')+' đ/con':'')))
   row.append(top)
  }else{
   top.append(node('b',m.name),node('span',price(m)+' · '+(m.zone||'chưa rõ khu vực')))
   row.append(top,node('small',m.text.replace(/\s+/g,' ').slice(0,180)))
  }
  if(m.ask.length)row.append(node('small','Cần kiểm lại: '+m.ask.join(', ')))
  if(m.url?.startsWith('https://'))row.append(link('Mở bài người bán ↗',m.url))
  return row
 }
 function card(deal){
  const item=node('article',undefined,'deal'),top=node('div',undefined,'deal-top'),foot=node('div',undefined,'bell-foot')
  if(deal.state==='new'){const dot=node('span',undefined,'bell-dot');dot.setAttribute('role','img');dot.setAttribute('aria-label','Kèo mới');top.append(dot)}
  top.append(node('span',deal.published_at?ago(deal.published_at):'Chưa rõ giờ đăng','bell-age'))
  if(deal.matches.length)top.append(node('span',deal.sure?'Khớp tốt':'Cần hỏi thêm','bell-tag'+(deal.sure?'':' maybe')))
  top.append(node('small',deal.zone||'Chưa rõ khu vực'))
  if(!deal.id.startsWith('radar/'))top.append(favoriteButton(deal.id,text=>{e('dealError').textContent=text}))
  item.append(top,node('h3','Khách tìm '+deal.want),node('p',deal.text,'deal-quote'))
  if(deal.matches.length){
   const found=node('ul');found.append(...deal.matches.map(match));item.append(found)
   if(deal.more)item.append(node('small','Còn '+deal.more+' bài khớp nữa'))
   const area=node('textarea');area.value=drafts.get(deal.id)??deal.message;area.setAttribute('aria-label','Tin nhắn soạn sẵn cho khách')
   area.oninput=()=>drafts.set(deal.id,area.value)
   const b=button('Chép tin nhắn',()=>copy(area,b),'primary');item.append(area);foot.append(b)
  }
  if(deal.url.startsWith('https://'))foot.append(link('Mở bài của khách ↗',deal.url))
  if(['sent','skip'].includes(deal.state))foot.append(node('small',deal.state==='sent'?'Đã nhắn':'Đã bỏ qua'),button('Đưa lại vào danh sách',()=>mark(deal,'seen')))
  else foot.append(button('Đã nhắn',()=>mark(deal,'sent')),button('Bỏ qua',()=>mark(deal,'skip')))
  item.append(foot)
  return item
 }
 function fold(id,title,deals){
  const box=e(id);box.hidden=!deals.length
  box.querySelector('summary').textContent=title+' · '+deals.length
  box.querySelector('div').replaceChildren(...deals.map(card))
 }
 function render(){
  const open=list.filter(d=>!['sent','skip'].includes(d.state)),paired=open.filter(d=>d.matches.length)
  // The server lists newest first, and sort() keeps that order inside each group.
  paired.sort((a,b)=>(b.state==='new')-(a.state==='new')||b.sure-a.sure)
  e('dealSummary').textContent=list.length?open.length+' khách tìm cá trong 7 ngày qua. '+paired.filter(d=>d.sure).length+' khớp tốt, '+paired.filter(d=>!d.sure).length+' cần hỏi thêm.':'Chưa có khách nào tìm cá trong 7 ngày qua. Quét thêm nhóm ở Thu thập.'
  e('leadRows').replaceChildren(...paired.map(card))
  fold('dealBare','Khách tìm mà chưa thấy ai bán',open.filter(d=>!d.matches.length))
  fold('dealDone','Đã nhắn hoặc bỏ qua',list.filter(d=>['sent','skip'].includes(d.state)))
 }
 function badge(n){known=n;e('dealNew').textContent=n?' · '+n+' mới':''}
 window.openDeals=async()=>{
  if(busy)return
  busy=true;loadedAt=Date.now()
  if(!list.length)e('dealSummary').textContent='Đang tìm kèo…'
  try{
   const result=await api({action:'list'})
   if(!result){if(!list.length)e('dealSummary').textContent='';return}
   list=result.deals;render()
   const ids=list.filter(d=>d.state==='new').map(d=>d.id).slice(0,200)
   if(ids.length){const left=await api({action:'seen',ids});if(left){badge(left.unread);window.dealCount?.(left.unread)}}
  }finally{busy=false}
 }
 // Called with every /state poll. New deals refresh the open list, unless a message is being edited.
 window.setDeals=n=>{
  const more=n>known;badge(n)
  if(more&&!e('dealBoard').hidden&&location.hash==='#listener'&&Date.now()-loadedAt>5000&&document.activeElement?.tagName!=='TEXTAREA')window.openDeals()
 }
})()
