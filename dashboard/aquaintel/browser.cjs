const path = require('node:path')
process.env.PLAYWRIGHT_BROWSERS_PATH = path.resolve(__dirname, '../.browsers')
const {chromium} = require('playwright-core')
const {identify, read, count} = require('./dom.cjs')
const cfg = require.main === module ? JSON.parse(process.argv[2]) : {}
const origin = new URL('https://www.facebook.com')
const profile = path.resolve(__dirname, '../.aquaintel/chromium-profile')
const log = console.error
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
class Blocked extends Error {}

async function authenticated(page) {
  const url = new URL(page.url())
  if (!/(^|\.)facebook\.com$/.test(url.hostname) || /^\/(checkpoint|login|recover|two_step_verification|auth_platform|challenge)/.test(url.pathname)) return false
  return (await page.context().cookies(origin.href)).some(c => c.name === 'c_user' && c.value)
}
async function check(page, guest = cfg.public) {
  const url = new URL(page.url())
  if (!/(^|\.)facebook\.com$/.test(url.hostname) || /^\/(checkpoint|login|recover|two_step_verification|auth_platform|challenge)/.test(url.pathname))
    throw new Blocked('Facebook yêu cầu đăng nhập hoặc xác minh. Đã dừng.')
  if (guest) {
    const prompt = page.getByText(/^(See more on Facebook|Xem thêm trên Facebook)$/i).first()
    if (await prompt.isVisible()) {
      const close = page.getByRole('button',{name:/^(close|đóng)$/i}).first()
      if (await close.isVisible()) {
        await close.click({timeout:2000})
        await prompt.waitFor({state:'hidden',timeout:2500}).catch(()=>{})
      }
      if (await prompt.isVisible()) throw new Blocked('Facebook yêu cầu đăng nhập để xem tiếp.')
    }
    if (await page.locator('input[type="password"]:visible').count() &&
        !await page.locator('[role="feed"],[role="article"],[data-ad-preview="message"]').count())
      throw new Blocked('Facebook yêu cầu đăng nhập để xem nội dung.')
  } else if (!await authenticated(page) || await page.locator('input[type="password"]:visible').count()) {
    throw new Blocked('Phiên hết hạn. Chạy python -m aquaintel login')
  }
  if (await page.getByText(/^(?:This content isn't available right now|Nội dung này hiện không hiển thị|You’re temporarily blocked|Bạn tạm thời bị chặn|Join group to see posts)$/i).count())
    throw new Blocked('Facebook giới hạn truy cập. Đã dừng.')
}
async function visit(page, url) {
  for (let attempt=0; attempt<2; attempt++) {
    try {
      const res = await page.goto(url, {waitUntil:'domcontentloaded', timeout:35000})
      if (res && [401,403,429].includes(res.status())) throw new Blocked('HTTP ' + res.status())
      if (!res?.ok()) throw new Error('HTTP ' + res?.status())
      await sleep(1600)
      return
    } catch(e) {
      if (attempt || e instanceof Blocked || page.isClosed()) throw e
      await sleep(2000)
    }
  }
}
async function expand(root, pattern, max) {
  for (let n=0; n<max; n++) {
    const button = root.getByRole('button', {name:pattern}).first()
    if (!await button.isVisible()) break
    try { await button.click({timeout:2000}) } catch { break }
    await sleep(550)
  }
}
const more = /^(xem thêm|see more)$/i
function mergeComments(feed, detail, limit) {
  const result = []
  const ids = new Set()
  for (const c of [...detail, ...feed]) {
    if (c.id && ids.has(c.id)) continue
    if (c.id) ids.add(c.id)
    result.push(c)
    if (result.length >= limit) break
  }
  return result
}

async function detail(page, post) {
  await visit(page, post.url)
  await check(page)
  const root = page.locator('[role="dialog"]:visible').filter({has:page.locator('a[href*="/posts/'+post.id+'"],[data-ad-preview="message"],[role="article"]')}).last()
  const box = await root.count() ? root : page.getByRole('main').first()
  await box.waitFor({timeout:7000})
  await expand(box, more, 2)
  await expand(box, /^(?:view|see|xem).*(?:comments?|replies|reply|bình luận|phản hồi|câu trả lời)|^\d+\s+(?:replies|reply|phản hồi|câu trả lời)$/i, 10)
  await expand(box, more, 8)
  await check(page)
  const landed = new URL(page.url())
  if (![ 'posts', 'permalink' ].some(kind => landed.pathname.replace(/\/$/, '') === '/groups/'+cfg.url+'/'+kind+'/'+post.id))
    throw new Error('Chuyển hướng khỏi bài')
  const data = await box.evaluate(read, cfg.comment_limit)
  post.comments = mergeComments(post.comments, data.comments, cfg.comment_limit)
  post.observed_commenters = Math.max(post.observed_commenters || 0, data.observed_commenters || 0) || null
  for (const c of post.comments) {
    c.post_id = post.id
    c.reactions = count(c.reactions)
  }
  if (await box.evaluate(identify, cfg.url) === post.id) {
    if (data.text && (!post.text || data.text.startsWith(post.text.slice(0,30)))) { post.text = data.text; post.truncated = data.truncated }
    post.published_at ??= data.published_at
  }
}
async function collect(feed) {
  const seen = new Set(cfg.seen)
  const encountered = new Set()
  const group = new URL('/groups/'+cfg.url+'/',origin)
  await visit(feed, group.href)
  await check(feed)
  cfg.url = new URL(feed.url()).pathname.split('/')[2] || cfg.url
  const tab = cfg.comments && !cfg.public ? await feed.context().newPage() : null
  const cards = feed.locator('[role="feed"] > div')
  const fallback = feed.locator('[role="main"] [role="article"]:not([aria-label*="comment" i]):not([aria-label*="bình luận" i])')
  await cards.or(fallback).first().waitFor({state:'attached',timeout:15000}).catch(()=>{})
  let idle=0, failures=0, missing=0, found=false
  for (let round=0; round<300 && idle<12 && seen.size<cfg.limit; round++) {
    await check(feed)
    const before = encountered.size
    const list = await cards.count() ? cards : fallback
    const nodes = await list.elementHandles()
    for (const [index,node] of nodes.entries()) {
      if (seen.size >= cfg.limit) break
      try {
        if (!await node.isVisible()) continue
        let id = await node.evaluate(identify,cfg.url)
        if (!id) {
          const a = await node.$('h2 ~ * a[role="link"],h3 ~ * a[role="link"],a[href="#"]')
          if (a) await a.hover({timeout:900}).catch(()=>{})
          id = await node.evaluate(identify,cfg.url)
        }
        if (!id) { missing++; continue }
        found = true
        encountered.add(id)
        if (seen.has(id)) continue
        const card = list.nth(index)
        if (await card.evaluate(identify,cfg.url,{timeout:1500}) !== id) continue
        await expand(card, more, 2)
        if (cfg.public && cfg.comments) {
          await expand(card, /^(view more comments|xem thêm bình luận|\d+ (replies|reply|phản hồi))$/i, 2)
        }
        const post = await node.evaluate(read, cfg.comments ? cfg.comment_limit : 0)
        if (await node.evaluate(identify,cfg.url) !== id) continue
        Object.assign(post, {id,source:group.href,url:new URL('posts/'+id+'/',group).href,
          collected_at:new Date().toISOString()})
        if (tab) {
          try { await detail(tab,post) }
          catch(e) {
            if (e instanceof Blocked || tab.isClosed()) throw e
            failures++
            log('Lỗi đọc bình luận',id,e.message.split('\n')[0])

          }
        }
        for (const c of post.comments || []) {
          c.post_id = id
          if (typeof c.reactions === 'string') c.reactions = count(c.reactions)
        }
        for (const key of ['reactions','comment_count','shares']) post[key]=count(post[key])
        process.stdout.write(JSON.stringify(post)+'\n')
        seen.add(id)
      } catch(e) {
        if (e instanceof Blocked || feed.isClosed() || tab?.isClosed()) throw e
        failures++
        log(e.message.split('\n')[0])
      }
    }
    await Promise.all(nodes.map(n=>n.dispose()))
    log(JSON.stringify({round,unique:seen.size,unidentified_card_views:missing,failures}))
    idle = before===encountered.size ? idle+1 : 0
    if (seen.size >= cfg.limit) break
    await feed.evaluate(()=>window.scrollBy(0,innerHeight*0.9))
    await sleep(1400)
  }
  if (!found) throw new Error('Không nhận diện được bài. Kiểm tra quyền xem nhóm và DOM.')
  if (seen.size < cfg.limit) log('Dừng cuộn trước giới hạn. Có thể chạy lại để tiếp tục.')
}
async function main() {
  if (process.env.CODEX_SANDBOX_NETWORK_DISABLED === '1')
    throw new Error('Sandbox không có mạng. Chạy run.command trong Terminal macOS.')
  if (!require('node:fs').existsSync(chromium.executablePath()))
    throw new Error('Chưa có Chromium riêng. Chạy ./run.command để cài đặt.')
  const ctx = await chromium.launchPersistentContext(cfg.public ? "" : profile, {
    executablePath:chromium.executablePath(),headless:false,viewport:null
  })
  try {
    const page = ctx.pages()[0] || await ctx.newPage()
    if (cfg.cmd === 'login' || cfg.login) {
      await visit(page,origin.href)
      log('Đăng nhập thủ công trong Chromium riêng. Chờ thông báo trước khi đóng.')
      while (!await authenticated(page)) {
        if (page.isClosed()) throw new Error('Đã đóng trang đăng nhập')
        await sleep(1000)
      }
      await sleep(2500)
      await check(page)
      log('Đã nhận diện phiên đăng nhập. ')
    }
    if (cfg.cmd === 'collect') await collect(page)
  } finally { await ctx.close() }
}
module.exports = {check,mergeComments}
if (require.main === module) main().catch(e=>{log(e.message.split('\n').slice(0,2).join('\n'));process.exitCode=1})
