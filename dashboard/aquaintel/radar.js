(()=>{
 const e=id=>document.getElementById(id)
 const statuses={new:'Mới',reviewed:'Đã kiểm tra',contacted:'Đã tiếp cận',converted:'Đã mua',dismissed:'Bỏ qua'}
 let rows=[], scanning=false, loaded=false
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const api=async body=>{
  const response=await fetch('/radar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await response.json()
  if(!response.ok)throw Error(data.error||'Không xử lý được yêu cầu.')
  rows=data.rows
  if(data.configured)e('radarKey').placeholder='Đã có key từ môi trường'
  render()
  return data
 }
 function searchLinks(){
  const area=e('radarSearch');area.replaceChildren()
  const names=e('radarKeywords').value.split(/[,;\n]/).map(x=>x.split('|')[0].trim()).filter(Boolean)
  for(const name of names.slice(0,5)){
   const q=encodeURIComponent(name+' cần mua')
   for(const [label,url] of [['TikTok','https://www.tiktok.com/search?q='+q],['Google','https://www.google.com/search?q='+q+'+-site%3Afacebook.com'],['YouTube','https://www.youtube.com/results?search_query='+q]]){
    const a=node('a',label+' · '+name+' ↗');a.href=url;a.rel='noopener noreferrer';area.append(a)
   }
  }
 }
 const showError=err=>{e('radarError').textContent=err.message||String(err)}
 function render(){
  const count=(status)=>rows.filter(r=>r.status===status).length
  e('radarNew').textContent=count('new')
  e('radarHot').textContent=rows.filter(r=>r.status==='new'&&r.score>=75).length
  e('radarContacted').textContent=count('contacted')
  e('radarConverted').textContent=count('converted')
  const query=e('radarQuery').value.trim().toLowerCase()
  const visible=rows.filter(r=>(!e('radarStatus').value||r.status===e('radarStatus').value)&&(!e('radarSource').value||r.source===e('radarSource').value)&&[r.product,r.text,r.intent,r.note].join(' ').toLowerCase().includes(query))
  e('radarCount').textContent=visible.length+' / '+rows.length+' tín hiệu · không phải số người duy nhất'
  const area=e('radarRows');area.replaceChildren()
  e('radarEmpty').hidden=visible.length>0
  for(const row of visible){
   const card=node('article',undefined,'radar-lead'),content=node('div'),side=node('aside'),head=node('div',undefined,'radar-lead-head')
   head.append(node('h3',row.product),node('span',row.via?row.via+' · '+row.source:row.source,'radar-tag'),node('span',row.score+' điểm','radar-tag radar-score'),node('span',row.intent,'radar-tag'))
   const stamp=row.published?new Date(row.published).toLocaleDateString('vi-VN'):'Chưa rõ ngày đăng'
   const source=node('a','Mở nguồn gốc ↗');source.href=row.url;source.rel='noopener noreferrer'
   content.append(head,node('p',row.text),node('small',stamp+(row.inferred?' · Tên cá suy từ tiêu đề, cần xác minh':'')),node('p'))
   content.lastChild.append(source)
   const draft=node('details'),summary=node('summary','Gợi ý phản hồi'),copy=node('div',row.draft,'radar-draft')
   draft.append(summary,copy);content.append(draft)
   const state=node('select');state.setAttribute('aria-label','Trạng thái cơ hội')
   for(const [id,label] of Object.entries(statuses)){const op=node('option',label);op.value=id;state.append(op)}
   state.value=row.status
   const note=node('input');note.placeholder='Ghi chú xử lý';note.maxLength=500;note.value=row.note;note.setAttribute('aria-label','Ghi chú')
   const save=node('button','Lưu trạng thái'),del=node('button','Xóa tín hiệu')
   save.onclick=async()=>{try{await api({action:'update',id:row.id,status:state.value,note:note.value});e('radarError').textContent=''}catch(err){showError(err)}}
   del.onclick=async()=>{if(!confirm('Xóa tín hiệu này?'))return;try{await api({action:'delete',id:row.id})}catch(err){showError(err)}}
   side.append(state,note,save,del);card.append(content,side);area.append(card)
  }
 }
 window.openRadar=(refresh=false)=>{if((loaded&&!refresh)||scanning)return;loaded=true;api({action:'list'}).catch(err=>{loaded=false;showError(err)})}
 e('radarKeywords').oninput=searchLinks
 for(const id of ['radarQuery','radarSource','radarStatus'])e(id).oninput=render
 e('radarScan').onsubmit=async ev=>{
  ev.preventDefault();if(scanning)return
  scanning=true;e('radarStart').disabled=true;e('radarError').textContent='';e('radarRunStatus').textContent='Đang quét YouTube, có thể mất vài phút…'
  try{
   const data=await api({action:'scan',keywords:e('radarKeywords').value,key:e('radarKey').value.trim()})
   const s=data.scan
   e('radarRunStatus').textContent='Đã đọc '+s.videos+' video, '+s.comments+' bình luận; '+s.matched+' tín hiệu phù hợp.'+(s.warnings.length?' '+s.warnings.length+' video không đọc được.':'')
  }catch(err){e('radarRunStatus').textContent='';showError(err)}
  finally{scanning=false;e('radarStart').disabled=false}
 }
 e('radarAlerts').onsubmit=async ev=>{
  ev.preventDefault();if(scanning)return
  scanning=true;e('radarAlertsBtn').disabled=true;e('radarError').textContent='';e('radarRunStatus').textContent='Đang đọc Google Alerts…'
  try{
   const data=await api({action:'alerts',keywords:e('radarKeywords').value,feed:e('radarFeed').value.trim()})
   e('radarRunStatus').textContent='Đã đọc '+data.scan.entries+' kết quả Google Alerts; '+data.scan.matched+' tín hiệu phù hợp.'
  }catch(err){e('radarRunStatus').textContent='';showError(err)}
  finally{scanning=false;e('radarAlertsBtn').disabled=false}
 }
 e('radarAdd').onsubmit=async ev=>{
  ev.preventDefault();e('radarError').textContent='';e('radarAddBtn').disabled=true
  try{await api({action:'add',keywords:e('radarKeywords').value,url:e('radarUrl').value.trim(),text:e('radarText').value,context:e('radarContext').value});e('radarAdd').reset();e('radarRunStatus').textContent='Đã lưu tín hiệu vào danh sách.'}
  catch(err){showError(err)}finally{e('radarAddBtn').disabled=false}
 }
 searchLinks()
})()
