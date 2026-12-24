// the way in: every s&p 500 symbol floats in depth, they sort themselves into one a to z wall, and the
// top 20 come forward and land on their own rows in the list. it only draws, the real page loads underneath
import { SAVED, niceDate } from './ranking.ts'

const KEY = 'entrance-played'
// how long it runs, and the hard stop that takes it away whatever happens
const LENGTH = 2300
const HARD_STOP = 2900

// first visit of the session only, and never on a link that opens something, a hidden tab or reduced motion
export function shouldPlay(w: Window): boolean {
  const { pathname, search, hash } = w.location
  if (pathname !== '/' || search || hash.replace(/^#\/?$/, '')) return false
  if (w.document.visibilityState === 'hidden' || w.matchMedia('(prefers-reduced-motion: reduce)').matches) return false
  if (w.sessionStorage.getItem(KEY)) return false
  w.sessionStorage.setItem(KEY, '1')
  return true
}

// starts it, and hands back a promise for when it's over (right away when it doesn't play)
export function runEntrance(): Promise<void> {
  return new Promise((done) => {
    let stop: () => void = done
    try {
      if (shouldPlay(window)) play((s) => (stop = s), done)
      else done()
    } catch {
      // no entrance is fine, the page is already there
      stop()
    }
  })
}

const clamp = (n: number) => Math.min(1, Math.max(0, n))
const mix = (a: number, b: number, t: number) => a + (b - a) * t
// how far through a move we are, soft at both ends
const smooth = (t: number, from: number, len: number) => {
  const x = clamp((t - from) / len)
  return x * x * x * (x * (x * 6 - 15) + 10)
}
// quick start and a long soft landing
const land = (t: number, from: number, len: number) => 1 - (1 - clamp((t - from) / len)) ** 4
// the same scatter every time, no two symbols on the same spot
const spread = (i: number, step: number) => (0.5 + i * step) % 1

interface Sym {
  text: string
  // drifting spot in the field: across, down and how far away
  x: number
  y: number
  z: number
  // place on the a to z wall
  col: number
  row: number
  // 0 to 19 for the top 20, -1 for everyone else
  top: number
}

function play(onStop: (stop: () => void) => void, done: () => void) {
  const root = document.documentElement
  const canvas = document.createElement('canvas')
  let frame = 0
  let over = false
  let caught = 0

  // takes everything away again. quiet is for a tap, the layer stays a moment to catch the rest of it
  function finish(keepCatching = false) {
    if (over) return
    over = true
    cancelAnimationFrame(frame)
    clearTimeout(limit)
    root.classList.remove('entering')
    window.removeEventListener('keydown', skip, true)
    window.removeEventListener('wheel', skip, true)
    window.removeEventListener('scroll', skip, true)
    window.removeEventListener('resize', resized)
    document.removeEventListener('visibilitychange', skip)
    if (keepCatching) {
      canvas.width = canvas.height = 0
      // the click of a tap comes right after the finger lifts, so the layer outlives it by a hair
      const drop = () => {
        caught = window.setTimeout(() => canvas.remove(), 60)
      }
      window.addEventListener('pointerup', drop, { once: true })
      window.addEventListener('pointercancel', drop, { once: true })
    } else {
      window.clearTimeout(caught)
      canvas.remove()
    }
    done()
  }
  const skip = () => finish()
  // phones send a resize for the address bar too, only a real turn or new width ends it
  const resized = () => root.clientWidth !== w && finish()
  const limit = window.setTimeout(skip, HARD_STOP)
  onStop(skip)

  canvas.setAttribute('aria-hidden', 'true')
  canvas.dataset.entrance = ''
  canvas.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:60'
  root.dataset.theme = localStorage.getItem('theme') === 'light' ? 'light' : 'dark'

  const w = root.clientWidth
  const h = window.innerHeight
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  canvas.width = w * dpr
  canvas.height = h * dpr
  const ctx = canvas.getContext('2d')!
  const css = getComputedStyle(root)
  const color = (name: string) => css.getPropertyValue(`--color-${name}`).trim()
  const [surface, ink, accent] = [color('surface'), color('ink'), color('accent')]
  const mono = css.getPropertyValue('--font-mono') || 'ui-monospace, SFMono-Regular, Menlo, monospace'

  // the wall fits the screen above the date line, more columns on a wide one
  const tall = h - 76
  const symbols = SAVED.symbols
  const cols = Math.max(9, Math.round(Math.sqrt((symbols.length * w) / tall / 2.1)))
  const rows = Math.ceil(symbols.length / cols)
  const ranks = new Map(SAVED.top.map((s, i) => [s.ticker, i]))
  const syms: Sym[] = symbols.map((text, i) => ({
    text,
    x: spread(i, 0.7548776662) - 0.5,
    y: spread(i, 0.569840291) - 0.5,
    z: 0.35 + spread(i, 0.6180339887) * 2.6,
    col: i % cols,
    row: Math.floor(i / cols),
    top: ranks.get(text) ?? -1,
  }))
  // far ones first so near ones cover them, the top 20 last of all
  const back = syms.filter((s) => s.top < 0).sort((a, b) => b.z - a.z)
  const front = syms.filter((s) => s.top >= 0).sort((a, b) => b.top - a.top)

  // each symbol drawn once onto a sheet, then stamped, which is much cheaper than drawing text every frame
  const PX = 26
  const cellW = PX * 4
  const cellH = PX * 1.4
  const across = 16
  const sheet = document.createElement('canvas')
  sheet.width = across * cellW * dpr
  sheet.height = Math.ceil(back.length / across) * cellH * dpr
  // done on the first frame, after the page has had its turn, so the list never waits for it
  function drawSheet() {
    const pen = sheet.getContext('2d')!
    pen.scale(dpr, dpr)
    pen.font = `600 ${PX}px ${mono}`
    pen.fillStyle = ink
    pen.textAlign = 'center'
    pen.textBaseline = 'middle'
    back.forEach((s, i) => pen.fillText(s.text, ((i % across) + 0.5) * cellW, (Math.floor(i / across) + 0.5) * cellH))
  }

  // where a symbol is on screen at time t: its drifting spot, blended into its place on the wall
  const wallX = (s: Sym) => ((s.col + 0.5) / cols - 0.5) * w * 0.96
  const wallY = (s: Sym) => ((s.row + 0.5) / rows - 0.5) * tall * 0.96 - 32
  const wallSize = Math.min((w * 0.96) / cols / 3.4, (tall * 0.96) / rows / 1.5)
  function place(s: Sym, t: number) {
    // the camera keeps pushing in at a steady pace until the sort takes over
    const push = t * 0.00095
    // anything that would pass the camera comes round again far away
    const z = 0.35 + ((s.z - 0.35 - push + 2.6) % 2.6)
    const deep = 1 / z
    // the sort runs across the wall from left to right as one wave
    const k = smooth(t, 480 + (s.col / cols) * 260, 640)
    // once the top 20 leave, the wall falls back
    const away = 1 - 0.3 * smooth(t, 1250, 900)
    return {
      x: w / 2 + mix(s.x * w * 1.9 * deep, wallX(s), k) * away,
      y: h / 2 + mix(s.y * h * 1.9 * deep, wallY(s), k) * away,
      size: mix(17 * deep, wallSize, k) * away,
      // far ones are fainter, and ones right at the lens or at the far end fade so none of them pop
      alpha: mix(clamp((z - 0.35) * 5) * clamp((2.95 - z) * 3) * mix(0.85, 0.24, clamp((z - 0.5) / 2)), 0.34, k),
      k,
    }
  }

  // the real symbol in the real row, measured fresh so late fonts or a longer notice can't make it miss
  function home(s: Sym) {
    const el = document.querySelector<HTMLElement>(`[data-symbol="${s.text}"]`)
    if (!el?.firstChild) return null
    const range = document.createRange()
    range.selectNodeContents(el)
    const box = range.getBoundingClientRect()
    const style = getComputedStyle(el)
    ctx.font = `600 ${style.fontSize} ${style.fontFamily}`
    const m = ctx.measureText(s.text)
    return { x: box.left + box.width / 2, y: box.top + m.fontBoundingBoxAscent, size: parseFloat(style.fontSize), family: style.fontFamily }
  }

  // when the first one leaves the wall, and which ones go
  const LEAVE = 1120
  let flying: Sym[] | null = null
  const onScreen = (at: { y: number } | null) => !!at && at.y > 0 && at.y < h - 4
  const made = performance.now()
  let start = 0
  let last = 0
  let slow = 0
  function draw(now: number) {
    // this runs outside the caller, so it needs its own safety net
    try {
      if (!start) {
        // the page goes first, nothing here starts until the list is on it. gives up waiting after a moment
        if (!document.querySelector('[data-symbol]') && now - made < 400) {
          frame = requestAnimationFrame(draw)
          return
        }
        drawSheet()
        start = last = now = performance.now()
      }
      const t = now - start
      // a machine that can't keep up goes straight to the page
      slow = now - last > 70 ? slow + 1 : 0
      last = now
      if (t >= LENGTH || slow >= 4) return finish()
      paint(Math.max(0, t))
      frame = requestAnimationFrame(draw)
    } catch {
      finish()
    }
  }

  function paint(t: number) {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, w, h)
    // the page shows through as this thins out
    const cover = 1 - smooth(t, 1340, 700)
    // a tap this late is meant for the page you can already see
    canvas.style.pointerEvents = cover < 0.4 ? 'none' : 'auto'
    ctx.globalAlpha = cover
    ctx.fillStyle = surface
    ctx.fillRect(0, 0, w, h)

    // everyone else, gone before the page's own text shows through
    const wall = 1 - smooth(t, 1100, 520)
    const arrive = mix(0.3, 1, smooth(t, 0, 300))
    back.forEach((s, i) => {
      const p = place(s, t)
      ctx.globalAlpha = p.alpha * wall * arrive
      if (ctx.globalAlpha < 0.01) return
      const f = p.size / PX
      ctx.drawImage(sheet, (i % across) * cellW * dpr, Math.floor(i / across) * cellH * dpr, cellW * dpr, cellH * dpr,
        p.x - (cellW * f) / 2, p.y - (cellH * f) / 2, cellW * f, cellH * f)
    })

    // the day the prices are from, so it's clear which ranking this is
    ctx.globalAlpha = smooth(t, 200, 300) * (1 - smooth(t, 1150, 300))
    ctx.fillStyle = ink
    ctx.textAlign = 'center'
    ctx.textBaseline = 'alphabetic'
    ctx.font = `500 14px ${css.fontFamily}`
    const day = `Closing prices through ${niceDate(SAVED.as_of_date)}`
    // a strip of page color behind it keeps it readable over the symbols
    const alpha = ctx.globalAlpha
    const wide = ctx.measureText(day).width + 32
    ctx.fillStyle = surface
    ctx.fillRect((w - wide) / 2, h - 62, wide, 34)
    ctx.fillStyle = ink
    ctx.globalAlpha = alpha * 0.8
    ctx.fillText(day, w / 2, h - 40)

    // the top 20 light up on the wall. the ones whose rows are on screen leave for them in order,
    // the rest of the list is further down the page, so those fade with the wall
    if (!flying && t >= LEAVE) flying = front.filter((s) => onScreen(home(s))).sort((a, b) => a.top - b.top)
    for (const s of front) {
      const p = place(s, t)
      const lit = smooth(t, 900, 260)
      const turn = flying?.indexOf(s) ?? -1
      const to = turn < 0 ? null : home(s)
      ctx.fillStyle = `color-mix(in srgb, ${accent} ${Math.round(lit * (1 - smooth(t, 1650, 500)) * 100)}%, ${ink})`
      if (!to) {
        ctx.font = `600 ${p.size}px ${mono}`
        ctx.globalAlpha = arrive * mix(p.alpha, 1, lit) * wall
        ctx.fillText(s.text, p.x, p.y + p.size * 0.35)
        continue
      }
      // one leaves after the other. each gets to the height of its own row first and then slides along it,
      // so no two share a path
      const left = LEAVE + turn * Math.min(55, 340 / flying!.length)
      const down = land(t, left, 380)
      const along = smooth(t, left, 560)
      // they swell toward you on the way, then settle at the size of the row
      const size = mix(p.size, to.size, along) + Math.sin(along * Math.PI) * 10
      ctx.font = `600 ${size}px ${to.family}`
      ctx.globalAlpha = 1
      ctx.fillText(s.text, mix(p.x, to.x, along), mix(p.y + p.size * 0.35, to.y, down))
    }
  }

  // a key works on the page as usual, a tap or click only skips since what's under it can't be seen yet
  window.addEventListener('keydown', skip, true)
  window.addEventListener('wheel', skip, { capture: true, passive: true })
  window.addEventListener('scroll', skip, true)
  window.addEventListener('resize', resized)
  document.addEventListener('visibilitychange', skip)
  canvas.addEventListener('pointerdown', () => finish(true))
  root.classList.add('entering')
  document.body.append(canvas)
  // covers the page from the start, the symbols come with the first frame
  ctx.fillStyle = surface
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  frame = requestAnimationFrame(draw)
}
