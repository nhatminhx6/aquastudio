const {test}=require('node:test')
const assert=require('node:assert/strict')
const code=require('node:fs').readFileSync('aquaintel/accounts.js','utf8')
function node(){return{hidden:true,children:[],textContent:'',setAttribute(){},append(...n){this.children.push(...n)},replaceChildren(...n){this.children=n}}}
function open(postMessage){
 const nodes={}
 const document={getElementById:id=>nodes[id]??=node(),createElement:node}
 const window={webkit:postMessage&&{messageHandlers:{facebook:{postMessage}}}}
 new Function('document','window','location','addEventListener','setInterval',code)(document,window,{hash:'#collect'},()=>{},()=>{})
 return nodes
}
const settle=()=>new Promise(setImmediate)
test('the web version has no account list',()=>{
 assert.equal(Object.keys(open()).length,0)
})
test('only another account can be used or removed',async()=>{
 const calls=[]
 const rows=[{id:'default',name:'Chính',current:false,removable:false,signedIn:true},{id:'b',name:'Phụ',current:true,removable:false,signedIn:false},{id:'c',name:'Ba',current:false,removable:true,signedIn:true}]
 const nodes=open(async body=>{calls.push(body);return rows})
 await settle()
 assert.equal(nodes.accounts.hidden,false)
 const labels=nodes.accountList.children.map(li=>li.children.slice(2).map(b=>b.textContent))
 assert.deepEqual(labels,[['Dùng','Đổi tên'],['Đổi tên'],['Dùng','Đổi tên','Xóa']])
 assert.equal(nodes.accountList.children[1].children[1].textContent,'Đang dùng · Chưa đăng nhập')
 nodes.accountList.children[0].children[2].onclick()
 await settle()
 assert.deepEqual(calls.at(-1),{action:'use',id:'default'})
})
test('a native error is shown',async()=>{
 const nodes=open(async()=>{throw new Error('hỏng')})
 await settle()
 assert.equal(nodes.accountError.textContent,'hỏng')
})
