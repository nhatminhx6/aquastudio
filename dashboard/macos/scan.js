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
// Facebook may wrap several posts in one feed child. Descend only through
// ambiguous wrappers; keep one unambiguous ID per extracted card.
const cards = []
let inspected = 0
function findCards(node, depth=0) {
  if (++inspected>800 || depth>10 || !visible(node)) return
  if(node.matches?.('[role="article"][aria-label*="comment" i],[role="article"][aria-label*="bình luận" i],[role="article"][aria-label*="reply" i],[role="article"][aria-label*="phản hồi" i]'))return
  const rect=node.getBoundingClientRect()
  if(rect.top>=innerHeight*2 || rect.bottom<=-innerHeight) return
  const id=identify(node,group)
  if(id){cards.push({card:node,id});return}
  for(const child of node.children||[])findCards(child,depth+1)
}
for(const node of feed.children)findCards(node)
const skipped = new Set(typeof excluded==="undefined"?[]:excluded)
const taken = new Set(seen)
const rows = []
const observed = []
for (const {card,id} of cards) {
  observed.push(id)
  if (skipped.has(id)||taken.has(id)) continue
  const buttons=[...card.querySelectorAll('[role=button],button')].filter(visible)
  const more=buttons.find(b=>b.closest('[data-ad-rendering-role="story_message"],[data-ad-preview="message"],[data-ad-comet-preview="message"]') && /^(Xem thêm|See more)$/i.test(b.innerText.trim()))
  if (more && tries[id] === undefined) {
    more.click()
    return {expand:id,rows,observed}
  }
  if (comments && (tries[id]||0)<4) {
    const replies=buttons.find(b=>/^(?:Xem thêm bình luận|Xem \d+ (?:phản hồi|câu trả lời)|View more comments|View \d+ replies)$/i.test(b.innerText.trim()) && !b.getAttribute('aria-haspopup'))
    // Never open a post modal from the feed. Only expand inline replies.
    if (replies && replies.closest('[role=article][aria-label]')) {
      replies.click()
      return {expand:id,rows,observed}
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
// Some layouts scroll an ancestor of the feed, not the document.
let scroller=null
for(let node=feed;node;node=node.parentElement){
  const style=getComputedStyle(node)
  if(/auto|scroll|overlay/.test(style.overflowY||'')&&node.scrollHeight>node.clientHeight+5){
    scroller=node;break
  }
}
const before=scroller?scroller.scrollTop:scrollY
const viewport=scroller?scroller.clientHeight:innerHeight
const distance=Math.max(120,Math.round(viewport*.85))
if(scroller)scroller.scrollTop+=distance
else window.scrollBy(0,distance)
const after=scroller?scroller.scrollTop:(window.scrollY??scrollY)
return {rows,observed,before,moved:after>before+2}
