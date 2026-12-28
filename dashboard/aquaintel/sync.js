;(()=>{
 const get=id=>document.getElementById(id)
 let busy=false,dirty=false,role='off'
 function fields(){
  const selected=get('peerRole').value
  get('peerHub').hidden=selected!=='hub'
  get('peerClient').hidden=get('peerClient').disabled=selected!=='client'
  const paired=get('peerTransport').value==='paired'
  get('peerSSH').disabled=get('peerSSH').hidden=paired
  get('peerAuto').hidden=!paired
  get('peerRun').hidden=role!=='client'||dirty
 }
 function describe(key,value){
  if(value===null)return 'Đã xóa hoặc đặt lại'
  if(key.startsWith('cash/')){
   const [day,kind,cat,name,qty,unit,price,total,note,removed]=value
   return [removed?'Đã xóa':'',day,({in:'Thu',out:'Chi',fee:'Phí',loss:'Cá chết',have:'Cá có sẵn'})[kind],cat,name,qty/1000+' '+unit+' × '+price.toLocaleString('vi-VN')+' đ',total.toLocaleString('vi-VN')+' đ',note].filter(Boolean).join(' · ')
  }
  if(key.startsWith('radar/'))return [value[0].text,value[0].url,value[2],value[1],value[3]].filter(Boolean).join('\n')
  if(key.startsWith('label/'))return [value[1],value[2].categories.join(', '),value[2].intents.join(', '),...value[2].entities.map(e=>e.name+' · '+e.category)].join('\n')
  if(key.startsWith('product/')){
   const [name,aliases,size,price,unit,stock,note]=value
   return [name,aliases,size,price?price.toLocaleString('vi-VN')+' đ/'+unit:'Chưa có giá',stock?'Còn hàng':'Hết hàng',note].filter(Boolean).join(' · ')
  }
  if(key.startsWith('shop/'))return value
  return JSON.stringify(value)
 }
 function review(items){
  get('peerReview').hidden=!items.length
  const list=get('peerConflicts')
  list.replaceChildren()
  for(const item of items){
   const row=document.createElement('article')
   const title=document.createElement('b')
   title.textContent=item.key.startsWith('cash/')?'Sổ thu chi':item.key.startsWith('label/')?'Phân loại bài '+JSON.parse(item.key.slice(6))[0]:item.key.startsWith('product/')?'Hàng của Fanpage':item.key.startsWith('shop/')?'Thông tin shop trên Fanpage':'Khách tiềm năng'
   row.append(title)
   for(const choice of ['local','remote']){
    const cell=document.createElement('div'),text=document.createElement('p'),button=document.createElement('button')
    text.textContent=describe(item.key,item[choice])
    button.textContent=choice==='local'?'Giữ bản máy này':'Giữ bản Mac mini'
    button.onclick=()=>request({action:'resolve',choice,key:item.key,token:item.token})
    cell.append(text,button)
    row.append(cell)
   }
   list.append(row)
  }
 }
 async function request(body,fill=false){
  if(busy)return
  busy=true
  get('peerError').textContent=''
  get('peerStatus').textContent=body.action==='run'?'Đang đồng bộ…':'Đang đọc trạng thái…'
  get('peerSave').disabled=get('peerRun').disabled=true
  try{
   const response=await fetch('/db-sync',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   if(!response.ok&&response.status===404)throw Error('Mở ứng dụng AquaIntel trên Mac để cấu hình.')
   const data=await response.json()
   if(!response.ok)throw Error(data.error)
   role=data.role
   const mini=role==='mini'
   get('peerMini').hidden=!mini
   get('peerForm').hidden=get('peerAbout').hidden=mini
   if(mini){get('peerStatus').textContent='Đang dùng '+data.host;review([]);return}
   if(fill){
    dirty=false
    get('peerRole').value=role
    get('peerTransport').value=data.transport||'ssh'
    get('peerHost').value=data.transport==='paired'?'':data.host||''
    get('peerPath').value=data.transport==='paired'?'':data.path||''
    get('peerMinutes').value=data.minutes||0
    get('peerFolder').textContent=data.folder
   }
   fields()
   const when=role==='hub'?data.last_peer:data.last
   const date=when?new Date(when*1000).toLocaleString('vi-VN'):'Chưa có lượt đồng bộ'
   get('peerStatus').textContent=data.busy?'Đang đồng bộ…':role==='off'?'Đã tắt đồng bộ':role==='hub'?'Trung tâm đang bật · '+date:date+(when?' · Đã gửi '+data.sent+' · Đã nhận '+data.received:'')
   get('peerError').textContent=data.error||''
   review(data.conflicts)
  }catch(e){get('peerStatus').textContent='';get('peerError').textContent=e.message}
  finally{busy=false;get('peerSave').disabled=get('peerRun').disabled=false}
 }
 get('peerForm').oninput=()=>{dirty=true;fields()}
 get('peerRole').onchange=fields
 get('peerForm').onsubmit=e=>{
  e.preventDefault()
  request({action:'save',role:get('peerRole').value,transport:get('peerTransport').value,host:get('peerHost').value,path:get('peerPath').value,minutes:Number(get('peerMinutes').value)},true)
 }
 get('peerRun').onclick=()=>request({action:'run'})
 window.openSync=(fill=true)=>request({action:'status'},fill)
})()
