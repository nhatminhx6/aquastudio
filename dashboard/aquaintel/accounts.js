// Facebook accounts in the collect tab. macos/Accounts.swift owns the list and the cookies.
(()=>{
 const el=id=>document.getElementById(id)
 const handler=()=>window.webkit?.messageHandlers?.facebook
 let shown=''
 function button(label,action,item){
  const b=document.createElement('button')
  b.type='button'
  b.textContent=label
  b.setAttribute('aria-label',label+' · '+item.name)
  b.onclick=()=>run(action,item.id)
  return b
 }
 function render(accounts){
  const key=JSON.stringify(accounts)
  if(key===shown)return
  shown=key
  el('accountList').replaceChildren(...accounts.map(item=>{
   const row=document.createElement('li'),name=document.createElement('b'),note=document.createElement('small')
   name.textContent=item.name
   note.textContent=(item.current?'Đang dùng · ':'')+(item.signedIn?'Đã đăng nhập':'Chưa đăng nhập')
   if(item.current)row.className='current'
   row.append(name,note)
   if(!item.current)row.append(button('Dùng','use',item))
   row.append(button('Đổi tên','rename',item))
   if(item.removable)row.append(button('Xóa','remove',item))
   return row
  }))
 }
 async function run(action,id){
  el('accountError').textContent=''
  try{render(await handler().postMessage({action,id}))}
  catch(error){el('accountError').textContent=error.message||String(error)}
 }
 if(!handler())return
 const refresh=()=>{if(location.hash==='#collect')run('list')}
 el('accounts').hidden=false
 el('addAccount').onclick=()=>run('add')
 addEventListener('hashchange',refresh)
 setInterval(refresh,4000)
 run('list')
})()
