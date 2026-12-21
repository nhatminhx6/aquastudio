// Functions passed to Playwright run in the page and cannot capture Node variables.
function identify(root, group) {
  const candidates = new Set()
  const media = new Set()
  const parents = new Set()
  for (const a of root.querySelectorAll('a[href]')) {
    const u = new URL(a.href, location.href)
    if (!/(^|\.)facebook\.com$/.test(u.hostname)) continue
    if (a.closest?.('[data-ad-rendering-role="story_message"]')) continue
    if (u.searchParams.has('comment_id')) {
      const parent=u.pathname.match(/^\/groups\/([^/]+)\/(?:posts|permalink)\/(\d+)\/?$/)
      if (parent?.[1]===group) parents.add(parent[2])
      continue
    }
    const pcb = (u.pathname + ' ' + u.searchParams.get('set')).match(/\b(?:pcb|gm)\.(\d+)\b/)
    if (pcb && location.pathname.split('/')[2] === group) media.add(pcb[1])
    const [, slug, id] = u.pathname.match(/^\/groups\/([^/]+)\/(?:posts|permalink)\/(\d+)\/?$/) || []
    const multi = u.searchParams.get('multi_permalinks')
    if (id && slug === group) candidates.add(id)
    if (u.pathname.replace(/\/$/, '') === '/groups/' + group && /^\d+$/.test(multi)) candidates.add(multi)
  }
  const ids = candidates.size ? candidates : media.size ? media : parents
  return ids.size === 1 ? [...ids][0] : null
}

function read(root, limit) {
  const all = (el, q) => Array.from(el.querySelectorAll(q))
  const comments = '[role="article"][aria-label*="comment" i],[role="article"][aria-label*="bình luận" i],[role="article"][aria-label*="phản hồi" i],[role="article"][aria-label*="reply" i]'
  const own = (el, q) => all(el, q).filter(n => n.closest(comments) === (el.matches(comments) ? el : null))
  const message = el => {
    const box = own(el, '[data-ad-preview="message"],[data-ad-comet-preview="message"],[data-ad-rendering-role="story_message"]')[0]
    if (box) return box.innerText.trim() || null
    if (el !== root) return own(el, 'div[dir="auto"]').filter(n => !n.closest('a,[role="button"]'))
      .map(n => n.innerText.trim()).filter(Boolean).join('\n') || null
    return null
  }
  const timestamp = el => {
    const time = own(el, 'time[datetime],abbr[data-utime]')[0]
    if (!time && el === root) {
      const header = (el.innerText || '').split('\n').slice(0,5).join('\n')
      const date = header.match(/(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) (\d{1,2} [A-Za-z]+ \d{4}) at (\d{1,2}:\d{2}(?: [AP]M)?)/i)
      if (date) {
        const ms = Date.parse(date[1]+' '+date[2])
        if (Number.isFinite(ms)) return new Date(ms).toISOString()
      }
    }
    return time?.dateTime || (time?.dataset.utime ? new Date(Number(time.dataset.utime)*1000).toISOString() : null)
  }
  const labels = el => own(el, '[aria-label],span,[role="button"]').filter(n => !n.closest('[data-ad-preview],[data-ad-comet-preview],[data-ad-rendering-role="story_message"]'))
    .flatMap(n => [n.getAttribute('aria-label'), n.innerText]).filter(Boolean).map(s => s.trim()
      .replace(/^.*,\s+(?=\d[\d.,]*\s*(?:k|m|nghìn|triệu)?\s+(?:cảm xúc|bình luận|lượt chia sẻ|reactions?|comments?|shares?)$)/i,'')
      .replace(/^(.*(?:cảm xúc|reactions?));.*$/i,'$1'))
  const metric = (strings, pattern) => {
    for (const s of strings) {
      const m = s.match(pattern)
      if (m) return m[1]
    }
    return null
  }
  const reactions = strings => metric(strings, /^(?:(?:all reactions|tất cả cảm xúc|cảm xúc)[:\s]+)([\d.,]+\s*(?:k|m|nghìn|triệu)?$)/i)
    || metric(strings, /^([\d.,]+\s*(?:k|m|nghìn|triệu)?)\s+(?:reactions?|cảm xúc|lượt thích|lượt bày tỏ cảm xúc)$/i)
  const strings = labels(root)
  const images = own(root, 'img').filter(n => n.closest('a[href*="/photo"]') || (n.width >= 150 && n.height >= 100))
    .map(n => n.currentSrc || n.src).filter(s => s.startsWith('https://'))
  const text = message(root)
  const visible = limit ? all(root, comments).slice(0, limit) : []
  const authors = visible.map(el => own(el, 'a[href*="/user/"]')[0]?.href?.split('?')[0]).filter(Boolean)
  return {
    observed_commenters: authors.length ? new Set(authors).size : null,
    truncated: /(?:xem thêm|see more)\s*$/i.test(text || '') ? true : null,
    text, published_at: timestamp(root), images: [...new Set(images)],
    reactions: reactions(strings) || (root.innerText || '').match(/(?:^|\n)(?:All reactions|Tất cả cảm xúc):\s*(\d[\d.,]*(?:K|M)?)(?=\n|$)/i)?.[1] || null,
    comment_count: metric(strings, /^([\d.,]+\s*(?:k|m|nghìn|triệu)?)\s+(?:comments?|bình luận)$/i),
    shares: metric(strings, /^([\d.,]+\s*(?:k|m|nghìn|triệu)?)\s+(?:shares?|lượt chia sẻ)$/i),
    comments: limit ? visible.map(el => {
      const link = own(el, 'a[href*="comment_id="]')[0]
      const p = link && new URL(link.href).searchParams
      const reply = p?.get('reply_comment_id')
      return {id: reply || p?.get('comment_id') || null, parent_comment_id: reply ? p.get('comment_id') : null,
        text: message(el), published_at: timestamp(el), reactions: reactions(labels(el))}
    }).filter(c => c.text || c.id) : null
  }
}

function count(raw) {
  if (!raw) return null
  const match = raw.trim().match(/^([\d.,]+)\s*(k|m|nghìn|triệu)?$/i)
  if (!match) return null
  const [, n, unit] = match
  if (!unit) return /^\d{1,3}([.,]\d{3})+$|^\d+$/.test(n) ? Number(n.replace(/[.,]/g,'')) : null
  const value = Number(n.replace(',', '.'))
  return Number.isFinite(value) ? Math.round(value * (/k|nghìn/i.test(unit) ? 1000 : 1000000)) : null
}
module.exports = {identify, read, count}
