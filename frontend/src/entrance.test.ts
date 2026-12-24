// checks the entrance's promises with a small stand-in for the browser. run with: npm test
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'

type Fn = (e?: unknown) => void
let now = 0
let frames: Fn[] = []
let timers = new Map<number, Fn>()
let listeners = new Map<string, Set<Fn>>()
let layers: { gone: boolean; on: Record<string, Fn> }[] = []
let classes = new Set<string>()
let store: Record<string, string> = {}
let broken = false

// things you can listen on, all sharing one list so leftovers are easy to count
const target = {
  addEventListener: (type: string, f: Fn) => (listeners.get(type) ?? listeners.set(type, new Set()).get(type)!).add(f),
  removeEventListener: (type: string, f: Fn) => listeners.get(type)?.delete(f),
}
const fire = (type: string) => [...(listeners.get(type) ?? [])].forEach((f) => f({}))
const left = () => [...listeners.values()].reduce((n, s) => n + s.size, 0)
const onPage = () => layers.filter((l) => !l.gone).length

// a pen that accepts any drawing call
const pen = () =>
  new Proxy({ measureText: () => ({ width: 10, fontBoundingBoxAscent: 8 }) } as Record<string, unknown>, {
    get: (t, k) => t[k as string] ?? (() => {}),
    set: (t, k, v) => ((t[k as string] = v), true),
  })

function browser({ hash = '', search = '', path = '/', reduced = false, hidden = false } = {}) {
  now = 0
  frames = []
  timers = new Map()
  listeners = new Map()
  layers = []
  classes = new Set()
  broken = false
  const document = {
    ...target,
    visibilityState: hidden ? 'hidden' : 'visible',
    documentElement: { clientWidth: 390, dataset: {}, classList: { add: (c: string) => classes.add(c), remove: (c: string) => classes.delete(c) } },
    body: { append: (l: { gone: boolean }) => (l.gone = false) },
    // the list is on the page, just with no text to measure
    querySelector: () => ({}),
    createElement: () => {
      const layer = {
        gone: true, style: {}, dataset: {}, on: {} as Record<string, Fn>, setAttribute() {},
        getContext: () => {
          if (broken) throw new Error('no canvas here')
          return pen()
        },
        remove() { layer.gone = true },
        addEventListener(type: string, f: Fn) { layer.on[type] = f },
      }
      layers.push(layer)
      return layer
    },
  }
  let id = 0
  const later = (f: Fn) => (timers.set(++id, f), id)
  const window = {
    ...target, document, innerHeight: 844, devicePixelRatio: 2,
    location: { pathname: path, search, hash },
    matchMedia: () => ({ matches: reduced }),
    sessionStorage: { getItem: (k: string) => store[k] ?? null, setItem: (k: string, v: string) => (store[k] = v) },
    setTimeout: later, clearTimeout: (i: number) => timers.delete(i),
  }
  Object.assign(globalThis, {
    window, document, localStorage: { getItem: () => 'dark' },
    getComputedStyle: () => ({ getPropertyValue: () => '#111', fontFamily: 'x' }),
    requestAnimationFrame: (f: Fn) => frames.push(f),
    cancelAnimationFrame: () => (frames = []),
    clearTimeout: window.clearTimeout,
  })
  Object.defineProperty(globalThis, 'performance', { value: { now: () => now }, configurable: true })
}

// moves the clock on, one frame at a time
function run(ms: number, step = 16) {
  for (const end = now + ms; now < end && frames.length; ) {
    now += step
    const batch = frames
    frames = []
    batch.forEach((f) => (f as (t: number) => void)(now))
  }
}

// nothing of the entrance is left on the page
function clean() {
  assert.equal(onPage(), 0)
  assert.equal(left(), 0)
  assert.equal(frames.length, 0)
  assert.equal(timers.size, 0)
  assert.equal(classes.size, 0)
}

const { runEntrance } = await import('./entrance.ts')
beforeEach(() => (store = {}))

test('plays once a session, is over by 2.5 seconds and cleans up', async () => {
  browser()
  const done = runEntrance()
  assert.equal(onPage(), 1)
  run(1200)
  assert.equal(onPage(), 1)
  run(1300)
  await done
  clean()
  // a refresh keeps the session, so it goes straight to the page
  browser()
  await runEntrance()
  clean()
})

for (const [name, opts] of Object.entries({
  'a sign in link': { hash: '#/login' }, 'a watchlist link': { hash: '#/watchlist' }, 'a link with a query': { search: '?ticker=KO' },
  'a deep path': { path: '/x' }, 'reduced motion': { reduced: true }, 'a tab in the background': { hidden: true },
})) {
  test(`skipped for ${name}`, async () => {
    browser(opts)
    await runEntrance()
    clean()
  })
}

for (const input of ['keydown', 'wheel', 'scroll', 'visibilitychange']) {
  test(`${input} ends it at once`, async () => {
    browser()
    const done = runEntrance()
    run(300)
    fire(input)
    await done
    clean()
  })
}

test('a tap ends it, and the layer catches the rest of that tap before it goes', async () => {
  browser()
  const done = runEntrance()
  run(300)
  layers[0].on.pointerdown()
  await done
  assert.equal(classes.size, 0)
  assert.equal(onPage(), 1)
  fire('pointerup')
  ;[...timers.values()].forEach((f) => f())
  timers.clear()
  assert.equal(onPage(), 0)
  assert.equal(frames.length, 0)
})

test('the page is fine when the drawing fails', async () => {
  browser()
  broken = true
  await runEntrance()
  clean()
})

test('a machine that keeps dropping frames goes straight to the page', async () => {
  browser()
  const done = runEntrance()
  run(500, 100)
  await done
  clean()
})

test('the hard stop ends it even when no frame ever comes', async () => {
  browser()
  const done = runEntrance()
  frames = []
  ;[...timers.values()].forEach((f) => f())
  await done
  clean()
})
