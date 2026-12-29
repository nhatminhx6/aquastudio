// Reads public Facebook Pages as a guest: no login, no profile, one Page at a time. Stops at the first wall.
const fs = require('node:fs')
const path = require('node:path')
process.env.PLAYWRIGHT_BROWSERS_PATH ||= path.resolve(__dirname, '../.browsers')
const {read} = require('./dom.cjs')
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))

// Runs in the page. The login form over the page is not touched.
function words() {
  const main = document.querySelector('[role="main"]')
  if (!main) return null
  const heading = [...main.querySelectorAll('h1')].map(n => n.innerText.trim()).find(Boolean)
  return {name: heading || document.title.replace(/\s*[|·-]\s*Facebook.*$/, ''), text: main.innerText.slice(0, 20000)}
}
function walled(url) {
  return !/(^|\.)facebook\.com$/.test(url.hostname) || /^\/(checkpoint|login|recover|two_step_verification|auth_platform|challenge)/.test(url.pathname)
}
async function open(page, url) {
  const reply = await page.goto(url, {waitUntil: 'domcontentloaded', timeout: 35000})
  if (reply && [401, 403, 429].includes(reply.status())) throw new Error('Facebook từ chối, đã dừng đọc Page.')
  await page.locator('[role="main"]').first().waitFor({timeout: 12000}).catch(() => {})
  await sleep(3000)
  if (walled(new URL(page.url()))) throw new Error('Facebook yêu cầu đăng nhập, đã dừng đọc Page.')
  return page.evaluate(words)
}
async function main() {
  const urls = JSON.parse(process.argv[2])
  let chromium
  try { ({chromium} = require('playwright-core')) } catch { throw new Error('Thiếu Playwright để đọc Page. Chạy pnpm install trong thư mục dashboard.') }
  const own = fs.existsSync(chromium.executablePath())
  const browser = await chromium.launch(own ? {headless: true} : {headless: true, channel: 'chrome'})
    .catch(() => { throw new Error('Không mở được Chrome để đọc Page. Cần Google Chrome, hoặc chạy run.command để cài Chromium.') })
  try {
    const page = await (await browser.newContext({locale: 'vi-VN'})).newPage()
    for (const [n, url] of urls.entries()) {
      if (n) await sleep(10000)
      const front = await open(page, url)
      if (!front) { process.stdout.write(JSON.stringify({url, missing: true}) + '\n'); continue }
      const posts = []
      for (const node of await page.locator('[role="main"] [role="article"]').elementHandles()) {
        const post = await node.evaluate(read, 0).catch(() => null)
        if (post?.text || post?.published_at) posts.push({text: post.text || '', published_at: post.published_at || ''})
      }
      const row = {url, name: front.name, about: front.text, posts}
      process.stdout.write(JSON.stringify(row) + '\n')
    }
  } finally { await browser.close() }
}
module.exports = {walled}
if (require.main === module) main().catch(e => { console.error(e.message.split('\n')[0]); process.exitCode = 1 })
