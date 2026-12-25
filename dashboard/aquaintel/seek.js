;(()=>{
 const e=id=>document.getElementById(id)
 let data={wants:[],posts:[],zones:[],groups:[]},picked=null,adding=false,queue=Promise.resolve(),scan={},filled=false
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const button=(text,run,cls)=>{const b=node('button',text,cls);b.type='button';b.onclick=run;return b}
 async function api(body){
  try{
   const response=await fetch('/seek',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   if([403,404].includes(response.status))throw Error('Thoát rồi mở lại AquaIntel để dùng phần này.')
   const result=await response.json()
   if(!response.ok)throw Error(result.error||'Không xử lý được yêu cầu.')
   e('seekError').textContent=''
   return result
  }catch(err){e('seekError').textContent=err.message;return null}
 }
 // One request at a time, so a click during a reload is answered after it and never lost.
 function call(body){return queue=queue.then(()=>run(body))}
 async function run(body){
  const result=await api(body)
  if(!result)return false
  data=result;picked=result.current;adding=!data.wants.length
  form();render()
  return true
 }
 const load=()=>call({action:'list',id:picked})
 function form(){
  const want=adding?null:data.wants.find(w=>w.id===picked)
  if(e('seekZone').options.length!==data.zones.length+1)e('seekZone').replaceChildren(new Option('Mọi nơi',''),...data.zones.map(z=>new Option(z,z)))
  e('seekWords').value=want?.words||'';e('seekDays').value=want?.days||7;e('seekZone').value=want?.zone||''
  e('seekDelete').hidden=!want;e('seekCancel').hidden=!adding||!data.wants.length
  const chips=data.wants.map(w=>{const b=button(w.words,()=>{adding=false;picked=w.id;load()});b.setAttribute('aria-pressed',String(!adding&&w.id===picked));return b})
  e('seekWants').replaceChildren(...chips,...(adding?[]:[button('+ Thêm món',()=>{adding=true;form();e('seekWords').focus()})]))
  if(!filled&&data.groups.length){e('seekGroups').value=data.groups.map(g=>'https://www.facebook.com/groups/'+g+'/').join('\n');filled=true;showGroups('seekGroups')}
  scanner()
 }
 const links=()=>e('seekGroups').value.split('\n').map(x=>x.trim()).filter(Boolean)
 function scanner(){
  const days=e('seekDays').value||7,plan=scan.schedule,running=scan.active&&plan?.days
  e('seekScan').textContent=running?'Dừng quét':'Quét Facebook '+days+' ngày'
  e('seekScan').disabled=!scan.embedded||(!running&&scan.active&&!plan?.enabled)
  e('seekScanTitle').textContent=running?'Đang quét '+plan.days+' ngày · nhóm '+Math.min(plan.results.length+1,plan.groups.length)+' / '+plan.groups.length:'Bên dưới là bài đã lưu trong máy'
  e('seekScanText').textContent=!scan.embedded?'Mở AquaIntel.app để quét thêm từ Facebook.':running?scan.message:'Bấm quét để đọc lùi đủ '+days+' ngày trong từng nhóm, có thể mất khá lâu.'+(plan?.enabled?' Lịch quét đang chạy sẽ tạm nghỉ rồi tự chạy lại.':'')
  e('seekGroupsTitle').textContent='Nhóm sẽ quét · '+links().length
 }
 const kinds={exact:['Đúng món',''],ask:['Cần hỏi số tầng',' maybe'],make:['Nhận đóng theo yêu cầu',' maybe']}
 function card(post){
  const item=node('article',undefined,'deal'),top=node('div',undefined,'deal-top'),foot=node('div',undefined,'bell-foot'),[name,cls]=kinds[post.fit]
  top.append(node('span',post.published_at?ago(post.published_at):'Chưa rõ giờ đăng','bell-age'),node('span',name,'bell-tag'+cls),node('small',post.zone||'Chưa rõ khu vực'))
  item.append(top,node('b',post.prices.length?post.prices.join(' · '):'Chưa ghi giá'))
  if(post.sizes.length)item.append(node('small','Kích thước: '+post.sizes.join(' · ')))
  item.append(node('p',post.text))
  if(post.url.startsWith('https://')){const a=node('a','Mở bài gốc ↗');a.href=post.url;a.rel='noopener noreferrer';foot.append(a)}
  const mark=(text,state)=>button(text,()=>call({action:'mark',post:post.id,state,id:picked}))
  if(post.state)foot.append(node('small',post.state==='asked'?'Đã hỏi':'Đã bỏ qua'),mark('Đưa lại vào danh sách',''))
  else foot.append(mark('Đã hỏi','asked'),mark('Bỏ qua','skip'))
  item.append(foot)
  return item
 }
 function render(){
  const want=data.wants.find(w=>w.id===picked),open=data.posts.filter(p=>!p.state),done=data.posts.filter(p=>p.state)
  const sure=open.filter(p=>p.fit==='exact').length
  e('seekSummary').textContent=!want?'':open.length?open.length+' bài trong '+want.days+' ngày qua, '+sure+' bài đúng món.':'Chưa thấy bài nào trong '+want.days+' ngày qua. Thử tăng số ngày hoặc quét Facebook.'
  e('seekRows').replaceChildren(...open.map(card))
  e('seekDone').hidden=!done.length
  e('seekDone').querySelector('summary').textContent='Đã hỏi hoặc bỏ qua · '+done.length
  e('seekDone').querySelector('div').replaceChildren(...done.map(card))
 }
 window.openSeek=load
 // Called with every /state poll. New posts show up as each group is finished.
 window.setSeek=s=>{
  const step=x=>x.schedule?.days?x.schedule.results.length+1:0,moved=step(scan)!==step(s)
  scan=s
  if(location.hash!=='#seek')return
  scanner()
  if(moved&&!adding&&!e('seekForm').contains(document.activeElement))load()
 }
 e('seekForm').onsubmit=ev=>{ev.preventDefault();call({action:'save',id:adding?null:picked,words:e('seekWords').value,days:Number(e('seekDays').value),zone:e('seekZone').value})}
 e('seekCancel').onclick=()=>{adding=false;form()}
 e('seekDelete').onclick=()=>{const want=data.wants.find(w=>w.id===picked);if(want&&confirm('Xóa món “'+want.words+'”?'))call({action:'delete',id:picked})}
 e('seekDays').oninput=e('seekGroups').oninput=scanner
 e('seekScan').onclick=async()=>{
  if(scan.active&&scan.schedule?.days){sync('stop');return}
  if(!e('seekDays').reportValidity())return
  const days=Number(e('seekDays').value)
  // The results must cover the days that are being read.
  if(!adding&&picked!==null&&!await call({action:'save',id:picked,words:e('seekWords').value,days,zone:e('seekZone').value}))return
  if(await api({action:'scan',days,urls:links()}))sync('state')
 }
})()
