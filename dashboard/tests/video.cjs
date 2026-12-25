const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const html=fs.readFileSync('aquaintel/ui.html','utf8')
const script=fs.readFileSync('aquaintel/video.js','utf8')
const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1])

test('video controls exist and tabs match panels',()=>{
 for(const [,id] of script.matchAll(/\be\('([^']+)'\)/g))assert.ok(ids.includes(id),id)
 const list=name=>[...html.matchAll(new RegExp(`data-video-${name}="([^"]+)"`,'g'))].map(m=>m[1])
 assert.deepEqual(list('tab'),list('panel'))
 const {presets,presetNames,upgrade}=new Function(script.slice(script.indexOf('const plain='),script.indexOf('const fresh='))+script.slice(script.indexOf('function upgrade('),script.indexOf('async function api('))+';return {presets,presetNames,upgrade}')()
 assert.deepEqual(Object.keys(presets),Object.keys(presetNames))
 for(const look of Object.values(presets))assert.deepEqual(Object.keys(look).sort(),list('look').sort())
 const old=look=>upgrade({data:{look,clips:[{path:'/a'}]}}).data
 assert.deepEqual(old({cast:.4,light:0}).clips[0].look,presets.vibrant)
 assert.deepEqual(old({cast:0,light:0}),{clips:[{path:'/a',look:presets.none}],watermark:true})
 assert.equal(upgrade({data:{clips:[],watermark:false}}).data.watermark,false)
})
test('preview time maps to the right clip and source time',()=>{
 const project={data:{clips:[{start:1,end:3,speed:1},{start:10,end:12,speed:.5},{start:0,end:4,speed:2}]}}
 const {locate,startOf}=new Function('project',script.slice(script.indexOf('const lengthOf='),script.indexOf('const missing='))+';return {locate,startOf}')(project)
 assert.equal(startOf(3),8)
 assert.deepEqual(locate(.5),{index:0,time:1.5})
 assert.deepEqual(locate(4),{index:1,time:11})
 assert.deepEqual(locate(7),{index:2,time:2})
 assert.deepEqual(locate(99),{index:2,time:4})
})
test('without the Mac app the tab explains itself and never saves',async()=>{
 const fields={},win={}
 const field=()=>new Proxy({style:{},dataset:{},append(){}},{get:(t,k)=>k in t?t[k]:undefined})
 new Function('window','document','fetch',script)(win,{getElementById:id=>fields[id]??=field(),createElement:field,querySelectorAll:()=>[]},()=>assert.fail('no request expected'))
 await win.openVideo()
 win.closeVideo()
 assert.equal(fields.videoOffline.hidden,false)
 assert.equal(fields.videoWork.hidden,true)
})
