// "Chạy AI" in tab #storage. aquaintel/deep.py does the work; closing this page does not stop it.
;(()=>{
 const e=id=>document.getElementById(id)
 const number=n=>n.toLocaleString('vi-VN')
 const span=s=>s<3600?Math.max(1,Math.round(s/60))+' phút':(s/3600).toLocaleString('vi-VN',{maximumFractionDigits:1})+' giờ'
 let timer=null,running=false,known={}
 async function api(action,more){
  const response=await fetch('/deep',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...more})})
  if(response.status===404)throw Error('Thoát rồi mở lại AquaIntel để dùng phần này.')
  const result=await response.json()
  if(!response.ok)throw Error(result.error||'Không xử lý được yêu cầu.')
  return result
 }
 function show(s){
  const ended=running&&!s.running
  running=s.running
  if(s.waiting!==undefined)known={waiting:s.waiting,read:s.read}
  const button=e('deepRun'),bar=e('deepBar'),left=n=>s.pace?', còn khoảng '+span(n*s.pace):''
  button.textContent=s.stopping?'Đang dừng…':s.running?'Dừng':'Chạy AI'
  button.classList.toggle('primary',!s.running)
  button.disabled=s.stopping||!s.running&&known.waiting===0
  bar.hidden=!s.running;bar.max=s.total||1;bar.value=s.done
  const gain=s.done?'Thêm được giá cho '+number(s.priced)+' bài, loại hàng cho '+number(s.grouped)+' bài.':''
  e('deepText').textContent=(s.running?[s.total?'Đang đọc '+number(s.done)+' / '+number(s.total)+' bài'+left(s.total-s.done)+'.':'Đang chuẩn bị…',gain]
   :[s.message,gain,known.waiting?number(known.waiting)+' bài đang chờ'+(s.pace?', chạy khoảng '+span(known.waiting*s.pace):'')+'.':known.waiting===0?'Không còn bài nào cần AI đọc.':'',known.read?'Đã đọc '+number(known.read)+' bài.':'']).filter(Boolean).join(' ')
  if(s.learned||s.dropped)e('deepText').textContent+=' Học thêm '+number(s.learned)+' mục'+(s.dropped?', bỏ '+number(s.dropped)+' mục không còn đúng':'')+'.'
  e('deepError').textContent=s.error||''
  e('deepAuto').checked=s.auto
  if(s.lessons)study(s.lessons,s.progress)
  clearTimeout(timer)
  if(s.running&&location.hash==='#storage')timer=setTimeout(()=>refresh('state'),3000)
  if(ended){window.storageChanged?.();refresh('count')}
 }
 const groups={fish:'Cá cảnh',plants:'Cây thủy sinh',equipment:'Thiết bị',tanks:'Hồ cá',materials:'Vật liệu',consumables:'Vật tư tiêu hao',invertebrates:'Tôm, tép, ốc'}
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const share=(n,all)=>all?Math.round(n/all*100)+'%':'—'
 function study(lessons,progress){
  const box=e('deepProgress'),now=progress[0],then=progress.at(-1)
  box.hidden=!now;box.replaceChildren()
  if(now)for(const [name,n,all] of [['Rõ loại hàng','grouped','posts'],['Tin rao có giá','priced','offers']]){
   const tile=node('div');tile.append(node('b',share(now[n],now[all])),node('span',name+(then!==now?' · ngày '+then.day.slice(8)+'/'+then.day.slice(5,7)+' là '+share(then[n],then[all]):'')));box.append(tile)
  }
  e('deepLessons').hidden=!lessons.length
  e('deepLessonsTitle').textContent='Đã tự học '+number(lessons.length)+' mục'
  e('deepLessonList').replaceChildren(...lessons.map(l=>{
   const row=node('div'),drop=node('button','Bỏ')
   drop.type='button';drop.setAttribute('aria-label','Bỏ '+l.phrase)
   drop.onclick=()=>{drop.disabled=true;refresh('ban',{kind:l.kind,phrase:l.phrase})}
   row.append(node('b',l.kind==='price'?'100'+l.phrase:l.phrase),node('span',l.kind==='price'?'là '+number(l.value*100)+' đồng':groups[l.value]||l.value),node('small',number(l.votes)+' lần xác nhận'),drop)
   return row
  }))
 }
 async function refresh(action,more){
  try{show(await api(action,more))}catch(err){e('deepError').textContent=err.message;e('deepRun').disabled=false}
 }
 e('deepRun').onclick=()=>{e('deepRun').disabled=true;if(!running){e('deepError').textContent='';e('deepText').textContent='Đang chuẩn bị…'}refresh(running?'stop':'start')}
 e('deepAuto').onchange=()=>refresh('auto',{on:e('deepAuto').checked})
 window.openDeep=()=>{if(!e('deepText').textContent)e('deepText').textContent='Đang đếm bài cần đọc…';refresh('count')}
 if(location.hash==='#storage')window.openDeep()
})()
