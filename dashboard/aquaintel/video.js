(()=>{
 const e=id=>document.getElementById(id)
 const native=body=>window.webkit.messageHandlers.video.postMessage(body)
 const connected=()=>!!window.webkit?.messageHandlers?.video
 const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
 const plain={auto:0,light:0,contrast:0,highlights:0,shadows:0,warmth:0,vivid:0,fish:0,water:0,plant:0,clarity:0,smooth:0,glow:0,vignette:0,mix:1}
 // Tuned on real aquarium footage under violet LED light.
 const presets={
  none:{...plain},
  natural:{...plain,auto:.9,contrast:.15,vivid:.3,fish:.35,water:.35,plant:.2,clarity:.25,smooth:.3},
  vibrant:{...plain,auto:.9,contrast:.3,vivid:.55,fish:.85,water:.75,plant:.3,clarity:.4,smooth:.35,vignette:.2},
  black:{...plain,auto:.9,contrast:.3,shadows:-.8,vivid:.45,fish:.8,water:-1,clarity:.35,smooth:.35,vignette:.5},
  planted:{...plain,auto:.85,light:.1,contrast:.2,vivid:.3,fish:.5,water:.2,plant:.8,clarity:.35,smooth:.3},
  marine:{...plain,auto:.5,contrast:.25,vivid:.6,fish:.7,water:.6,clarity:.4,smooth:.35,vignette:.15},
  cinema:{...plain,auto:.75,contrast:.3,highlights:-.45,warmth:.25,vivid:.25,fish:1,water:.9,clarity:.35,smooth:.35,glow:.2,vignette:.45},
  bright:{...plain,auto:.9,light:.3,contrast:.05,highlights:-.2,shadows:.5,vivid:.35,fish:.4,water:.2,plant:.3,clarity:.2,smooth:.4}
 }
 const presetNames={none:'Màu gốc',natural:'Tự nhiên',vibrant:'Cá rực',black:'Nền đen',planted:'Thủy sinh',marine:'Biển xanh',cinema:'Điện ảnh',bright:'Trong sáng'}
 const fresh=()=>({id:null,name:'Video mới',data:{ratio:'9:16',fit:'fill',clips:[],
  caption:{name:'',size:'',price:'',contact:'',style:'card',position:'bottom',logo:''},music:{path:'',volume:.5},volume:1,watermark:true}})
 let projects=[],project=fresh(),info=new Map(),chosen=0,ready=false,exporting=false
 let saveTimer,loadTimer,saving=Promise.resolve(),dirty=false,removeTimer,compare=false,thumbs=new Map()

 const fail=error=>{e('videoError').textContent=error?error.message||String(error):''}
 const base=path=>path.split('/').pop()
 const clock=value=>{const s=Math.max(0,value);return Math.floor(s/60)+':'+(s%60).toFixed(1).padStart(4,'0')}
 const lengthOf=clip=>(clip.end-clip.start)/clip.speed
 const startOf=index=>project.data.clips.slice(0,index).reduce((sum,clip)=>sum+lengthOf(clip),0)
 // Translate the preview position into a clip and a time inside its source file.
 function locate(time){
  let at=0
  for(const [index,clip] of project.data.clips.entries()){
   if(time<at+lengthOf(clip)||index===project.data.clips.length-1)return {index,time:Math.min(clip.end,clip.start+(time-at)*clip.speed)}
   at+=lengthOf(clip)
  }
 }
 const missing=()=>project.data.clips.some(clip=>{const i=info.get(clip.path);return i?.missing||i?.broken})

 // Projects from the first version had one colour setting for the whole video.
 function upgrade(item){
  const old=item.data.look
  if(old){
   const look=Object.values(old).some(Boolean)?presets.vibrant:presets.none
   for(const clip of item.data.clips)clip.look??={...look}
   delete item.data.look
  }
  item.data.watermark??=true
  return item
 }
 async function api(body){
  const response=await fetch('/video',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await response.json()
  if(!response.ok)throw Error(data.error||'Không lưu được dự án.')
  return data
 }
 // Saves run one after another so a new project is only created once.
 function save(){
  clearTimeout(saveTimer)
  if(!dirty)return saving
  dirty=false
  const target=project,body={action:'save',name:target.name.trim()||'Video mới',data:structuredClone(target.data)}
  saving=saving.then(async()=>{
   if(target.removed)return
   if(target.id!==null)body.id=target.id
   try{
    target.id=(await api(body)).id
    if(!projects.includes(target))projects.unshift(target)
    if(target===project){e('videoSaved').textContent='Đã lưu';projectList()}
   }catch(error){
    if(target===project){dirty=true;e('videoSaved').textContent='Chưa lưu được';fail(error)}
   }
  })
  return saving
 }
 function changed(seek,delay=140){
  dirty=true
  e('videoSaved').textContent='Đang lưu…'
  clearTimeout(saveTimer);saveTimer=setTimeout(save,700)
  preview(seek,delay)
 }
 function preview(seek,delay=0){
  clearTimeout(loadTimer)
  loadTimer=setTimeout(async()=>{
   if(!connected())return
   const target=project
   try{
    if(!target.data.clips.length||missing()){await native({action:'clear'});place();return}
    await native({action:'load',compare,project:target.data,...(seek===undefined?{}:{seek})})
    if(target===project){fail();place()}
   }catch(error){if(target===project){fail(error);place()}}
  },delay)
 }
 function place(){
  if(!connected()||!ready)return
  const box=e('videoStage').getBoundingClientRect()
  const visible=!e('video').hidden&&project.data.clips.length>0&&!missing()&&box.width>0
  native({action:'frame',x:box.x,y:box.y,width:box.width,height:box.height,visible}).catch(fail)
 }
 function transport(time,playing){
  const total=startOf(project.data.clips.length),seek=e('videoSeek')
  e('videoPlay').disabled=seek.disabled=!total||missing()
  seek.max=total||1
  seek.value=Math.min(time,total)
  e('videoPlay').textContent=playing?'❚❚':'▶'
  e('videoPlay').setAttribute('aria-label',playing?'Dừng':'Phát')
  e('videoTime').textContent=clock(Math.min(time,total))+' / '+clock(total)
 }
 function shape(){
  const [w,h]=project.data.ratio.split(':').map(Number),area=e('videoArea')
  const width=Math.min(area.clientWidth,area.clientHeight*w/h)
  e('videoStage').style.width=width+'px'
  e('videoStage').style.height=width*h/w+'px'
  place()
 }

 function projectList(){
  const pick=e('videoProjects');pick.replaceChildren()
  if(!projects.includes(project))pick.append(new Option(project.name+' (chưa lưu)','new'))
  for(const item of projects)pick.append(new Option(item.name,item.id))
  pick.value=project.id===null?'new':project.id
 }
 function button(label,title,action,cls){
  const b=node('button',label,cls);b.type='button';b.title=title;b.setAttribute('aria-label',title)
  b.onclick=event=>{event.stopPropagation();action()}
  return b
 }
 function clipList(){
  const area=e('videoClips'),clips=project.data.clips;area.replaceChildren()
  chosen=Math.min(chosen,Math.max(0,clips.length-1))
  clips.forEach((clip,index)=>{
   const meta=info.get(clip.path)||{},row=node('article',undefined,'video-clip'),head=node('div',undefined,'video-clip-head')
   if(index===chosen)row.classList.add('chosen')
   const image=node(meta.thumb?'img':'span',undefined,'video-thumb');if(meta.thumb){image.src=meta.thumb;image.alt=''}
   const text=node('button',undefined,'video-clip-name');text.type='button'
   const detail=node('small',meta.missing?'Không tìm thấy file':meta.broken?'Không đọc được file':clock(lengthOf(clip)))
   text.append(node('b',(index+1)+'. '+base(clip.path)),detail)
   text.onclick=()=>{chosen=index;clipList();preview(startOf(index))}
   const move=step=>{clips.splice(index+step,0,...clips.splice(index,1));chosen=index+step;clipList();changed(startOf(chosen))}
   const up=button('↑','Đưa clip lên',()=>move(-1)),down=button('↓','Đưa clip xuống',()=>move(1))
   up.disabled=!index;down.disabled=index===clips.length-1
   head.append(image,text,up,down,button('×','Bỏ clip khỏi dự án',()=>{clips.splice(index,1);clipList();changed()}))
   row.append(head)
   if(meta.missing||meta.broken)row.append(button('Chọn lại file','Chọn lại file cho clip này',()=>replace(clip),'video-wide'))
   else if(index===chosen)row.append(editor(clip,index,meta,detail))
   area.append(row)
  })
  e('videoEmpty').hidden=clips.length>0
  lookClip()
  transport(Number(e('videoSeek').value)||0,false)
  const total=clips.reduce((sum,clip)=>sum+lengthOf(clip),0)
  e('videoTotal').textContent=clips.length?clips.length+' clip · '+clock(total):''
  controls()
 }
 function lookClip(){
  const clips=project.data.clips,pick=e('videoLookClip')
  e('videoLookEmpty').hidden=clips.length>0
  e('videoLookTools').hidden=!clips.length
  pick.replaceChildren(...clips.map((clip,index)=>new Option((index+1)+'. '+base(clip.path),index)))
  pick.value=chosen
  e('videoLookAll').hidden=clips.length<2
  presetThumbs()
 }
 async function presetThumbs(){
  const clip=project.data.clips[chosen],panel=document.querySelector('[data-video-panel=look]')
  if(!clip||panel.hidden||missing())return
  const key=clip.path+'|'+clip.start.toFixed(1)
  const paint=images=>document.querySelectorAll('[data-video-preset]').forEach((b,i)=>{b.firstElementChild.style.backgroundImage=images[i]?'url('+images[i]+')':''})
  if(!thumbs.has(key)){
   paint([])
   const wait=native({action:'looks',path:clip.path,time:clip.start+Math.min(1,(clip.end-clip.start)/2),looks:Object.values(presets)})
   thumbs.set(key,wait)
   if(thumbs.size>30)thumbs.delete(thumbs.keys().next().value)
   wait.catch(()=>thumbs.delete(key))
  }
  try{
   const images=await thumbs.get(key),now=project.data.clips[chosen]
   if(now&&now.path+'|'+now.start.toFixed(1)===key)paint(images)
  }catch(error){fail(error)}
 }
 function editor(clip,index,meta,detail){
  const box=node('div',undefined,'video-trim'),low=meta.begin||0,high=meta.duration||clip.end
  const refresh=()=>{
   detail.textContent=clock(lengthOf(clip))
   for(const [key,input,out] of sliders){input.value=clip[key];out.textContent=clock(clip[key]-low)}
   e('videoTotal').textContent=project.data.clips.length+' clip · '+clock(startOf(project.data.clips.length))
  }
  const set=(key,value)=>{
   clip[key]=key==='start'?Math.max(low,Math.min(value,clip.end-.1)):Math.min(high,Math.max(value,clip.start+.1))
   refresh()
   changed(key==='start'?startOf(index):Math.max(startOf(index),startOf(index+1)-.05))
  }
  const sliders=['start','end'].map(key=>{
   const label=node('label',key==='start'?'Bắt đầu':'Kết thúc'),out=node('output'),input=node('input')
   input.type='range';input.min=low;input.max=high;input.step='any'
   input.oninput=()=>set(key,Number(input.value))
   label.append(out,input);box.append(label)
   return [key,input,out]
  })
  const marks=node('div',undefined,'video-pair')
  for(const [key,label] of [['start','Cắt đầu tại đây'],['end','Cắt cuối tại đây']])marks.append(button(label,label+' theo khung đang xem',async()=>{
   try{
    const spot=locate(await native({action:'position'}))
    if(spot.index!==index){fail('Khung đang xem thuộc clip khác. Bấm vào clip đó trước.');return}
    set(key,spot.time)
   }catch(error){fail(error)}
  }))
  const row=node('div',undefined,'video-pair'),speed=node('select'),label=node('label','Tốc độ'),mute=node('label',undefined,'video-check'),check=node('input')
  for(const value of [.5,.75,1,1.25,1.5,2])speed.append(new Option(value+'x',value))
  speed.value=clip.speed
  speed.onchange=()=>{clip.speed=Number(speed.value);refresh();changed(startOf(index))}
  check.type='checkbox';check.checked=clip.muted
  check.onchange=()=>{clip.muted=check.checked;changed()}
  label.append(speed);mute.append(check,node('span','Tắt tiếng clip'));row.append(label,mute)
  box.append(marks,row);refresh()
  return box
 }
 function controls(){
  const data=project.data,look=data.clips[chosen]?.look||plain
  document.querySelectorAll('[data-video-ratio]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.videoRatio===data.ratio))
  document.querySelectorAll('[data-video-preset]').forEach(b=>b.setAttribute('aria-pressed',Object.entries(presets[b.dataset.videoPreset]).every(([k,v])=>k==='mix'||look[k]===v)))
  document.querySelectorAll('[data-video-look]').forEach(i=>{const v=look[i.dataset.videoLook];i.value=v;i.previousElementSibling.textContent=Math.round(v*100)})
  document.querySelectorAll('[data-video-caption]').forEach(i=>{if(i.value!==data.caption[i.dataset.videoCaption])i.value=data.caption[i.dataset.videoCaption]})
  e('videoFit').value=data.fit
  e('videoWatermark').checked=data.watermark
  e('videoLogoName').textContent=data.caption.logo?base(data.caption.logo):'Chưa chọn'
  e('videoLogoClear').hidden=!data.caption.logo
  e('videoMusicName').textContent=data.music.path?base(data.music.path):'Chưa chọn'
  e('videoMusicClear').hidden=!data.music.path
  for(const [id,value] of [['videoMusicVolume',data.music.volume],['videoVolume',data.volume]]){e(id).value=value;e(id).previousElementSibling.textContent=Math.round(value*100)+'%'}
  e('videoExport').disabled=exporting||!data.clips.length||missing()
  e('videoRemove').hidden=project.id===null
 }
 async function probe(paths){
  const wanted=[...new Set(paths)].filter(path=>!info.has(path))
  if(wanted.length)for(const item of await native({action:'probe',paths:wanted}))info.set(item.path,item)
 }
 async function show(next){
  project=next;chosen=0;dirty=false
  fail()
  disarm()
  e('videoName').value=project.name
  e('videoSaved').textContent=project.id===null?'':'Đã lưu'
  projectList();clipList();shape()
  try{
   for(const clip of project.data.clips)if(info.get(clip.path)?.missing)info.delete(clip.path)
   await probe(next.data.clips.map(clip=>clip.path))
  }catch(error){fail(error)}
  if(next===project){clipList();preview(0)}
 }
 async function add(){
  const target=project
  try{
   const found=await native({action:'pick',kind:'video',many:true})
   if(target!==project||!found.length)return
   const usable=found.filter(item=>!item.missing&&!item.broken&&item.duration-(item.begin||0)>=.1)
   for(const item of usable)info.set(item.path,item)
   const room=40-target.data.clips.length,added=usable.slice(0,room)
   if(added.length){
    chosen=target.data.clips.length
    target.data.clips.push(...added.map(item=>({path:item.path,start:item.begin||0,end:item.duration,speed:1,muted:false,look:{...(target.data.clips.at(-1)?.look||presets.cinema)}})))
    clipList();changed(startOf(chosen),0)
   }
   if(usable.length>room)fail('Mỗi dự án tối đa 40 clip.')
   else if(usable.length<found.length)fail('Bỏ qua '+(found.length-usable.length)+' file không đọc được.')
  }catch(error){fail(error)}
 }
 async function replace(clip){
  try{
   const [item]=await native({action:'pick',kind:'video'})
   if(!item)return
   if(item.missing||item.broken){fail('Không đọc được file này.');return}
   info.set(item.path,item)
   const old=clip.path
   // The same footage may be used by several clips.
   for(const other of project.data.clips)if(other.path===old){
    const low=item.begin||0
    other.path=item.path
    other.end=Math.min(other.end,item.duration)
    if(other.start<low||other.end-other.start<.1){other.start=low;other.end=item.duration}
   }
   clipList();changed(0,0)
  }catch(error){fail(error)}
 }
 async function file(kind,set){
  try{
   const [item]=await native({action:'pick',kind})
   if(item){set(item.path);controls();changed()}
  }catch(error){fail(error)}
 }
 function disarm(){clearTimeout(removeTimer);e('videoRemove').textContent='Xóa';delete e('videoRemove').dataset.armed}
 function progress(on){
  exporting=on
  e('videoProgress').hidden=!on
  e('videoBar').value=0
  controls()
 }
 window.videoEvent=event=>{
  if(event.type==='time'){transport(event.value,event.playing);return}
  if(event.type==='progress'){e('videoBar').value=event.value;e('videoPercent').textContent='Đang xuất '+Math.round(event.value*100)+'%';return}
  progress(false)
  e('videoDone').hidden=event.type!=='done'
  if(event.type==='done')e('videoDoneName').textContent='Đã xuất '+event.name
  if(event.type==='failed')fail('Xuất video thất bại. '+event.message)
  shape()
 }
 window.openVideo=async()=>{
  e('videoOffline').hidden=connected();e('videoWork').hidden=!connected()
  if(!connected())return
  if(ready){requestAnimationFrame(shape);return}
  ready=true
  try{
   const saved=await api({action:'list'})
   projects=saved.projects.map(upgrade)
   await show(projects[0]||project)
   const names=await api({action:'names'})
   e('videoFish').replaceChildren(...names.map(name=>new Option(name,name)))
  }catch(error){ready=projects.length>0;fail(error)}
 }
 window.closeVideo=()=>{if(ready){save();place()}}

 e('videoProjects').onchange=async()=>{
  const id=Number(e('videoProjects').value)
  await save()
  const next=projects.find(item=>item.id===id)
  if(next)await show(next)
 }
 e('videoNew').onclick=async()=>{await save();await show(fresh())}
 e('videoRemove').onclick=async()=>{
  const b=e('videoRemove')
  if(!b.dataset.armed){b.dataset.armed='1';b.textContent='Bấm lần nữa để xóa';removeTimer=setTimeout(disarm,4000);return}
  disarm();clearTimeout(saveTimer)
  const target=project
  try{
   await saving
   await api({action:'remove',id:target.id})
   target.removed=true
   projects=projects.filter(item=>item!==target)
   await show(projects[0]||fresh())
  }catch(error){fail(error)}
 }
 e('videoName').oninput=()=>{project.name=e('videoName').value;dirty=true;e('videoSaved').textContent='Đang lưu…';clearTimeout(saveTimer);saveTimer=setTimeout(save,700)}
 e('videoAdd').onclick=e('videoAddFirst').onclick=add
 e('videoFit').onchange=()=>{project.data.fit=e('videoFit').value;changed()}
 document.querySelectorAll('[data-video-ratio]').forEach(b=>b.onclick=()=>{project.data.ratio=b.dataset.videoRatio;controls();shape();changed()})
 document.querySelectorAll('[data-video-tab]').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('[data-video-tab]').forEach(x=>x.setAttribute('aria-pressed',x===b))
  document.querySelectorAll('[data-video-panel]').forEach(x=>x.hidden=x.dataset.videoPanel!==b.dataset.videoTab)
  presetThumbs()
 })
 for(const [key,label] of Object.entries(presetNames)){
  const b=node('button');b.type='button';b.dataset.videoPreset=key
  b.append(node('span'),node('b',label))
  b.onclick=()=>{const clip=project.data.clips[chosen];if(!clip)return;clip.look={...presets[key]};controls();changed(undefined,0)}
  e('videoPresets').append(b)
 }
 document.querySelectorAll('[data-video-look]').forEach(i=>i.oninput=()=>{
  const clip=project.data.clips[chosen];if(!clip)return
  clip.look[i.dataset.videoLook]=Number(i.value);controls();changed(undefined,40)
 })
 e('videoLookClip').onchange=()=>{chosen=Number(e('videoLookClip').value);clipList();preview(startOf(chosen))}
 e('videoLookAll').onclick=()=>{const look=project.data.clips[chosen].look;for(const clip of project.data.clips)clip.look={...look};changed();e('videoSaved').textContent='Đã dùng cho '+project.data.clips.length+' clip'}
 e('videoCompare').onclick=()=>{
  compare=!compare
  e('videoCompare').setAttribute('aria-pressed',compare);e('videoCompareHint').hidden=!compare
  preview(undefined,0)
 }
 document.querySelectorAll('[data-video-caption]').forEach(i=>i.oninput=()=>{project.data.caption[i.dataset.videoCaption]=i.value;changed()})
 e('videoWatermark').onchange=()=>{project.data.watermark=e('videoWatermark').checked;changed()}
 e('videoLogo').onclick=()=>file('image',path=>{project.data.caption.logo=path})
 e('videoLogoClear').onclick=()=>{project.data.caption.logo='';controls();changed()}
 e('videoMusic').onclick=()=>file('audio',path=>{project.data.music.path=path})
 e('videoMusicClear').onclick=()=>{project.data.music.path='';controls();changed()}
 e('videoMusicVolume').oninput=()=>{project.data.music.volume=Number(e('videoMusicVolume').value);controls();changed()}
 e('videoVolume').oninput=()=>{project.data.volume=Number(e('videoVolume').value);controls();changed()}
 e('videoExport').onclick=async()=>{
  fail();e('videoDone').hidden=true
  exporting=true;controls()
  try{
   await save()
   const started=await native({action:'export',project:project.data,name:(project.data.caption.name||project.name).trim()||'Video cá'})
   if(started){progress(true);e('videoPercent').textContent='Đang xuất 0%';shape()}
   else{exporting=false;controls()}
  }catch(error){exporting=false;controls();fail(error)}
 }
 const play=()=>native({action:'play'}).catch(fail)
 e('videoPlay').onclick=play
 e('videoSeek').oninput=()=>native({action:'seek',time:Number(e('videoSeek').value)}).catch(fail)
 document.addEventListener?.('keydown',event=>{
  if(event.code!=='Space'||e('video').hidden||e('videoPlay').disabled||event.target.closest?.('button,select,textarea,summary,input:not([type=range])'))return
  event.preventDefault();play()
 })
 e('videoCancel').onclick=()=>native({action:'cancel'}).catch(fail)
 e('videoReveal').onclick=()=>native({action:'reveal'}).catch(fail)
 if(window.ResizeObserver)new ResizeObserver(()=>{if(!e('video').hidden)shape()}).observe(e('videoArea'))
 window.addEventListener?.('resize',()=>{if(!e('video').hidden)shape()})
})()
