// Executed in an isolated WebKit world, in the group feed only.
if (!/(^|\.)facebook\.com$/.test(location.hostname)) return {error:'Trang chuyển hướng ra ngoài Facebook'}
if (/^\/(checkpoint|login|recover|two_step_verification|auth_platform|challenge)/.test(location.pathname))
  return {login:true}
const feed = document.querySelector('[role=feed]')
const visible = n => n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden'
const dialog = [...document.querySelectorAll('[role=dialog]')].find(visible)
if (dialog || (!feed && document.querySelector('input[type=password]'))) return {login:true}
if (!feed) return {waiting:true}
const slug = location.pathname.split('/')[2]
if (location.pathname.split('/')[1]!=='groups'||slug!==group) return {error:'URL nhóm thay đổi. Kiểm tra lại link nhóm.'}
const cards = [...feed.children].filter(n=>visible(n)&&n.getBoundingClientRect().top<innerHeight*2 && n.getBoundingClientRect().bottom>-innerHeight)
const skipped = new Set(typeof excluded==="undefined"?[]:excluded)
const taken = new Set(seen)
const rows = []
const observed = []
let expanded = false
for (const card of cards) {
  const id=identify(card,group)
  if (!id) continue
  observed.push(id)
  if (skipped.has(id)||taken.has(id)) continue
  const buttons=[...card.querySelectorAll('[role=button],button')].filter(visible)
  const more=buttons.find(b=>b.closest('[data-ad-rendering-role="story_message"],[data-ad-preview="message"],[data-ad-comet-preview="message"]') && /^(Xem thêm|See more)$/i.test(b.innerText.trim()))
  if (more && tries[id] === undefined) {
    more.click()
    return {expand:id}
  }
  if (comments && (tries[id]||0)<4) {
    const replies=buttons.find(b=>/^(?:Xem thêm bình luận|Xem \d+ (?:phản hồi|câu trả lời)|View more comments|View \d+ replies)$/i.test(b.innerText.trim()) && !b.getAttribute('aria-haspopup'))
    // Never open a post modal from the feed. Only expand inline replies.
    if (replies && replies.closest('[role=article][aria-label]')) {
      replies.click()
      return {expand:id}
    }
  }
  const row=read(card,comments?50:0)
  if (identify(card,group)!==id) continue
  row.id=id
  row.collected_at=new Date().toISOString()
  for(const k of ['reactions','comment_count','shares']) row[k]=count(row[k])
  for(const c of row.comments||[]) { c.post_id=id; c.reactions=count(c.reactions) }
  rows.push(row)
  taken.add(id)
}
const before=scrollY
window.scrollBy(0,Math.round(innerHeight*.85))
return {rows,observed,before}
