;(()=>{
 const e=id=>document.getElementById(id)
 const kinds={any:'Mọi tin',buy:'Tìm mua',sell:'Rao bán',question:'Hỏi đáp',talk:'Chuyện trò'}
 let data={rules:[],alerts:[],unread:0},kind='any',editing=null,loaded=false,busy=false
 let feed={posts:[],total:0},view='match',picked='',ready=false,asked='',limit=200,heat='',latest=0,timer,mark,loadedAt=0,marking=false
 let offers=0 // New deals, counted by deals.js.
 // Alerts first shown during this visit keep their dot and place after the badge clears.
 const news=new Set()
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const button=(text,run)=>{const b=node('button',text);b.type='button';b.onclick=run;return b}
 function count(n){n+=offers;e('bellCount').hidden=!n;e('bellCount').textContent=n>99?'99+':n||''}
 async function api(body){
  try{
   const response=await fetch('/listener',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   if(response.status===404)throw Error('Thoát rồi mở lại AquaIntel để dùng phần này.')
   const result=await response.json()
   if(!response.ok)throw Error(result.error||'Không xử lý được yêu cầu.')
   data=result;loaded=true;e('bellError').textContent=''
   render()
   return result
  }catch(err){e('bellError').textContent=err.message;return null}
 }
 function choose(value){
  kind=value
  document.querySelectorAll('[data-bell-kind]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.bellKind===value)))
 }
 function edit(rule){
  editing=rule?.id??null
  e('bellWords').value=rule?.words||''
  e('bellSave').textContent=rule?'Lưu':'Báo chuông món này'
  e('bellCancel').hidden=!rule
  if(rule){choose(rule.kind);show('all');e('bellWords').focus()}
  typed()
 }
 function render(){
  count(data.unread)
  const rules=e('bellRules');rules.replaceChildren()
  for(const rule of data.rules){
   const row=node('div',undefined,'bell-rule'+(rule.enabled?'':' off')),info=node('div')
   info.append(node('span',kinds[rule.kind],'bell-tag '+rule.kind),node('b',rule.words))
   if(rule.also.length)info.append(node('small','Nhận cả: '+rule.also.join(', ')))
   const remove=button('Xóa',()=>{
    if(!remove.dataset.armed){remove.dataset.armed='1';remove.textContent='Bấm lần nữa để xóa';return}
    if(editing===rule.id)edit()
    api({action:'delete',id:rule.id})
   })
   row.append(info,button(rule.enabled?'Tạm dừng':'Nghe lại',()=>api({action:'toggle',id:rule.id,enabled:!rule.enabled})),button('Sửa',()=>edit(rule)),remove)
   rules.append(row)
  }
  e('bellManage').hidden=!data.rules.length
  if(!data.rules.some(r=>r.id===picked))picked=''
  rows()
 }
 // The date alone hides how fresh a post is, so the newest ones get the hottest color.
 const heats=[['h30',30,'Trong 30 phút'],['h60',60,'Trong 1 giờ'],['h180',180,'Trong 3 giờ'],['h1440',1440,'Trong 24 giờ'],['old',Infinity,'Cũ hơn']]
 function heatOf(row){
  const age=(Date.now()-Date.parse(row.published_at||''))/6e4
  return Number.isNaN(age)?'none':heats.find(h=>age<=h[1])[0]
 }
 const isNew=a=>!a.seen||news.has(a.id)
 function show(value){
  view=value
  const deal=value==='deal'
  e('bellBoard').hidden=deal;e('dealBoard').hidden=!deal
  if(deal)window.openDeals()
  document.querySelectorAll('[data-bell-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.bellView===value)))
  rows()
 }
 const title=rule=>(rule.kind==='any'?'':kinds[rule.kind]+' ')+rule.words
 const pick=id=>{picked=id;heat='';rows()}
 // New ones first, then the latest posting date. Undated posts sink, as in Mọi bài.
 const order=(a,b)=>isNew(b)-isNew(a)||!!b.published_at-!!a.published_at||timeOf(b)-timeOf(a)
 const readAll=()=>api({action:'read_all',upto:Math.max(0,...data.alerts.map(a=>a.id))})
 function card(row,rule,open){
  const fresh=rule&&isNew(row)
  const item=node('article',undefined,'bell-item '+heatOf(row)),head=node('div'),foot=node('div',undefined,'bell-foot')
  if(fresh){const dot=node('span',undefined,'bell-dot');dot.setAttribute('role','img');dot.setAttribute('aria-label','Tin mới');head.append(dot)}
  head.append(node('span',row.published_at?ago(row.published_at):'Chưa rõ giờ đăng','bell-age'))
  if(!rule&&row.purpose)head.append(node('span',kinds[row.purpose],'bell-tag '+row.purpose))
  if(row.comment)head.append(node('small','Bình luận'))
  if(row.post)head.append(favoriteButton(row.post,text=>{e('bellError').textContent=text}))
  item.append(head,timeNode(row),node('p',row.line||'Bài chỉ có ảnh hoặc video','bell-line'))
  if(row.text.trim()!==row.line.trim()){
   const more=node('details');more.dataset.key=view+row.id;more.open=open.has(more.dataset.key)
   more.append(node('summary','Xem cả tin'),node('p',row.text));item.append(more)
  }
  if(row.url.startsWith('https://')){
   const link=node('a','Mở bài gốc ↗');link.href=row.url;link.rel='noopener noreferrer'
   foot.append(link)
  }
  item.append(foot)
  return item
 }
 function rows(){
  const area=e('bellRows'),matches=view==='match',minutes=matches?0:Number(e('bellTime').value),since=minutes?Date.now()-minutes*6e4:0
  const source=matches?data.alerts.filter(a=>!picked||a.rule===picked).sort(order):feed.posts
  // A short window needs a real posting date. The time we first saw a post says nothing about its age.
  const inTime=source.filter(a=>!since||(a.published_at||minutes>1440?timeOf(a)>=since:false))
  const open=new Set([...area.querySelectorAll('details[open]')].map(d=>d.dataset.key))
  area.replaceChildren()
  e('bellForm').hidden=matches||view==='deal'
  e('bellWatch').hidden=!matches
  e('bellTime').hidden=matches
  e('bellAdd').hidden=!matches
  e('bellPick').replaceChildren(...(data.rules.length>1?[{id:''},...data.rules]:[]).map(rule=>{
   const own=data.alerts.filter(a=>!rule.id||a.rule===rule.id),fresh=own.filter(a=>!a.seen).length
   const b=button((rule.id?title(rule):'Tất cả')+' · '+own.length+(fresh?' ('+fresh+' mới)':''),()=>pick(rule.id))
   b.setAttribute('aria-pressed',String(picked===rule.id))
   return b
  }))
  e('bellReadAll').hidden=!matches||!data.unread
  e('bellNew').textContent=data.unread?' · '+data.unread+' mới':''
  const shown=heat?inTime.filter(a=>heatOf(a)===heat):inTime,tally={};for(const row of inTime){const h=heatOf(row);tally[h]=(tally[h]||0)+1}
  // Only the newest posts are loaded, so the oldest color on screen is not fully counted.
  const cut=!matches&&feed.posts.length<feed.total,last=heats.findLastIndex(h=>tally[h[0]])
  e('bellHeat').replaceChildren(...[...heats,['none',0,'Chưa rõ giờ đăng']].filter(h=>h[0]!=='none'||tally.none||heat==='none').map(([key,,label],i)=>{
   const partial=cut&&i>=last,b=button(label+(cut&&i>last?'':' · '+(tally[key]||0)+(cut&&i===last?'+':'')),()=>{
    heat=heat===key?'':key
    // Older posts may not be loaded yet.
    if(heat&&partial){limit=2000;load()}
    rows()
   })
   b.className=key;b.dataset.heat=key;b.setAttribute('aria-pressed',String(heat===key))
   return b
  }))
  e('bellHeat').hidden=!inTime.length&&!heat
  e('bellEmpty').hidden=shown.length>0
  e('bellEmpty').textContent=!matches&&!ready?'Đang tải bài…':(since||heat)&&source.length?'Không có bài nào trong khoảng thời gian này.':matches?!loaded?'Đang tải…':data.rules.length?'Chưa có bài nào khớp. Có bài mới thì chuông sẽ hiện số.':'Chưa theo dõi món nào. Bấm Thêm món để bắt đầu.':asked?'Chưa có bài nào khớp “'+asked+'”.':'Chưa có bài nào. Vào Thu thập để quét nhóm.'
  e('bellMore').hidden=matches||feed.posts.length>=feed.total
  e('bellMore').textContent='Hiện thêm · đang có '+feed.posts.length+' / '+feed.total+' bài'
  // One block per watched item, so a post is never far from the reason it is listed.
  const groups=matches?data.rules.filter(r=>!picked||r.id===picked).map(rule=>[rule,shown.filter(a=>a.rule===rule.id)]).filter(g=>g[1].length||!heat).sort((a,b)=>b[1].some(isNew)-a[1].some(isNew)):[[null,shown]]
  for(const [rule,list] of groups){
   if(rule&&shown.length){
    const top=node('div',undefined,'bell-group')
    top.append(node('h3',title(rule)),node('small',list.length?list.length+' bài'+(rule.enabled?'':' · đang tạm dừng'):'Chưa có bài nào khớp'))
    area.append(top)
   }
   // Every new one stays visible, since seeing them clears the badge.
   const few=rule&&!picked&&groups.length>1?Math.max(5,list.filter(isNew).length):list.length
   for(const row of list.slice(0,few))area.append(card(row,rule,open))
   if(list.length>few)area.append(button('Xem hết '+list.length+' bài '+title(rule),()=>{const h=heat;pick(rule.id);heat=h;rows();e('listener').scrollIntoView()}))
  }
  // Seeing the alerts is enough to clear the badge, unless a filter hides some of them.
  const unseen=data.alerts.filter(a=>!a.seen)
  if(matches&&unseen.length&&!marking&&!document.hidden&&location.hash==='#listener'&&unseen.every(a=>shown.includes(a))){
   for(const a of unseen)news.add(a.id)
   marking=true;readAll().finally(()=>{marking=false})
  }
 }
 async function load(){
  const turn=++latest,words=e('bellWords').value.trim()
  try{
   const response=await fetch('/listener',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'feed',kind,words,limit})})
   const result=await response.json()
   if(turn!==latest)return
   if(!response.ok)throw Error(result.error||'Không tải được bài.')
   feed=result;asked=words;ready=true;e('bellError').textContent='';rows()
  }catch(err){if(turn===latest)e('bellError').textContent=err.message}
 }
 function typed(){
  e('bellSave').disabled=!e('bellWords').value.trim()
  limit=200;clearTimeout(timer);timer=setTimeout(load,300)
 }
 // Called with every /state poll, on any tab.
 window.setBell=state=>{
  if(state.unread===undefined)return
  window.setDeals(offers=state.deals||0)
  count(state.unread)
  const plan=state.schedule?.enabled?state.schedule:null
  e('bellSource').hidden=false
  e('bellSource').className='bell-source'+(plan?'':' warn')
  e('bellSourceText').textContent=plan?(plan.hunt?'Đang săn tin mới ở ':'Đang tự quét ')+plan.groups.length+' nhóm, nghỉ '+plan.minutes+' phút giữa các vòng.':'Chưa bật lịch quét nhóm, nên chuông chỉ báo khi anh tự quét. Bật Thu thập định kỳ và Săn tin mới để nghe liên tục.'
  const now=[state.key,state.rows?.length,state.schedule?.results?.length,state.syncStamp].join()
  if(loaded&&location.hash==='#listener'&&now!==mark&&Date.now()-loadedAt>10000){mark=now;loadedAt=Date.now();load()}
  if(loaded&&location.hash==='#listener'&&state.unread!==data.unread&&!busy){busy=true;api({action:'list'}).finally(()=>{busy=false})}
 }
 window.openListener=async()=>{
  news.clear();load();picked=heat='';e('bellDone').textContent=''
  show(offers?'deal':'match')
  await api({action:'list'})
 }
 window.dealCount=n=>{offers=n;count(data.unread)}
 setInterval(()=>{if(loaded&&location.hash==='#listener'&&!document.hidden)rows()},60000)
 document.querySelectorAll('[data-bell-kind]').forEach(b=>{b.onclick=()=>{choose(b.dataset.bellKind);typed()}})
 document.querySelectorAll('[data-bell-view]').forEach(b=>{b.onclick=()=>{heat='';if(editing!==null){edit();choose('any')}show(b.dataset.bellView)}})
 e('bellWords').oninput=typed
 e('bellMore').onclick=()=>{limit+=200;load()}
 e('bellCancel').onclick=()=>{edit();choose('any');show('match')}
 e('bellAdd').onclick=()=>{e('bellDone').textContent='';edit();choose('any');show('all');e('bellWords').focus()}
 e('bellTime').onchange=rows
 e('bellReadAll').onclick=readAll
 document.addEventListener('visibilitychange',()=>{if(loaded&&location.hash==='#listener')rows()})
 e('bellForm').onsubmit=async event=>{
  event.preventDefault()
  e('bellSave').disabled=true;e('bellDone').textContent=''
  const result=await api({action:'save',kind,words:e('bellWords').value,...(editing===null?{}:{id:editing})})
  e('bellSave').disabled=false
  if(!result)return
  const own=editing??Math.max(...result.rules.map(r=>r.id))
  edit();choose('any');heat='';picked=own;show('match')
  e('bellDone').textContent='Đã lưu. '+(result.added?'Có '+result.added+' bài cũ khớp, xem bên dưới. ':'Chưa có bài cũ nào khớp. ')+'Tin mới sẽ hiện số ở chuông.'
 }
})()
