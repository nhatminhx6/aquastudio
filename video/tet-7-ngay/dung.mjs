// node dung.mjs <thư mục khung> [giây,giây,... | phần/tổng]  — 1/3 là phần đầu trong 3 phần chạy song song; bỏ trống thì vẽ mọi khung
import http from 'http';import fs from 'fs';import path from 'path';import {createRequire} from 'module';import {fileURLToPath} from 'url';
const day=path.dirname(fileURLToPath(import.meta.url)),goc=path.resolve(day,'../..');
const {chromium}=createRequire(goc+'/dashboard/package.json')('playwright-core');
const [ra,ds]=process.argv.slice(2);fs.mkdirSync(ra,{recursive:true});
const kieu={'.html':'text/html','.json':'application/json','.png':'image/png','.woff2':'font/woff2'};
const sv=http.createServer((q,r)=>{const p=path.join(goc,decodeURIComponent(new URL(q.url,'http://x').pathname));if(!p.startsWith(goc+path.sep)||!kieu[path.extname(p)]||!fs.existsSync(p)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':kieu[path.extname(p)]});fs.createReadStream(p).pipe(r)});
await new Promise(k=>sv.listen(0,'127.0.0.1',k));
const b=await chromium.launch({channel:'chrome',headless:true}),p=await b.newPage();p.on('pageerror',e=>console.error('LỖI',e.message));
await p.goto(`http://127.0.0.1:${sv.address().port}/video/${path.basename(day)}/canh.html`);const dai=await p.evaluate(()=>sanSang);
const tong=Math.floor(dai*30),moi=[...Array(tong).keys()],[ph,sl]=(ds||'').split('/').map(Number);
const n=sl?moi.slice(Math.floor(tong*(ph-1)/sl),Math.floor(tong*ph/sl)):ds?ds.split(',').map(x=>Math.round(x*30)):moi;
for(const i of n){const s=await p.evaluate(i=>toi(i,true),i);fs.writeFileSync(`${ra}/${String(i).padStart(5,'0')}.jpg`,Buffer.from(s,'base64'));if(i%300==0&&!ds)console.log(i)}
await b.close();sv.close();
