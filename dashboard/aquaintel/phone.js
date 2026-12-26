// The iPhone part of #dbSync. aquaintel/phone.py does the work.
;(()=>{
 const get=id=>document.getElementById(id)
 let link=''
 async function request(action){
  get('phoneError').textContent='';get('phoneStatus').textContent=''
  try{
   const response=await fetch('/phone',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})})
   // The web version, or an app opened before this part existed.
   if(response.status===404||response.status===400&&action==='status'){get('phone').hidden=true;return}
   const data=await response.json()
   if(!response.ok)throw Error(data.error)
   get('phone').hidden=false
   link=data.link||''
   get('phoneOn').hidden=data.on
   for(const id of ['phonePair','phoneCopy','phoneReset','phoneOff'])get(id).hidden=!data.on
   get('phoneError').textContent=data.error||''
   get('phoneHosts').textContent=data.on?data.name+' · '+data.hosts.join(' · '):''
   const image=get('phoneCode')
   image.hidden=true
   if(!data.on)return
   const png=await window.webkit?.messageHandlers?.facebook?.postMessage({action:'qr',text:link}).catch(()=>null)
   if(typeof png==='string'){image.src='data:image/png;base64,'+png;image.hidden=false}
   else get('phoneStatus').textContent='Chưa vẽ được mã QR. Bấm Chép mã rồi dán vào app trên iPhone.'
  }catch(e){get('phoneError').textContent=e.message}
 }
 get('phoneOn').onclick=()=>request('on')
 get('phoneOff').onclick=()=>request('off')
 get('phoneReset').onclick=()=>request('reset')
 get('phoneCopy').onclick=async()=>{
  try{await navigator.clipboard.writeText(link);get('phoneStatus').textContent='Đã chép mã.'}
  catch{get('phoneError').textContent='Không chép được mã.'}
 }
 window.openPhone=()=>request('status')
})()
