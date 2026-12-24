import { useEffect, useState } from 'react'
import savedFile from '../../models/front_page.json' with { type: 'json' }

// one stretch of years from the seed test, next to spy over the same dates
export interface Period {
  dates: string[]
  annual_return: { mean: number; low: number; high: number }
  spy_annual_return: number
  max_drawdown: number
  spy_max_drawdown: number
  sharpe_over_cash: number
  spy_sharpe_over_cash: number
  gap_to_spy: { gap_per_year: number; low: number; high: number }
  runs_behind_spy: Record<string, number>
}

export interface Backtest {
  tested_on: string
  runs: number
  periods: Period[]
}

// the model doing the ranking. backtest is null when its recipe was never tested
export interface RankModel {
  trained_through: string | null
  // true while the model being served still learned from the prices before i repaired them
  before_price_repair: boolean
  backtest: Backtest | null
}

export interface Pick {
  ticker: string
  name: string
  rank: number
  sector: string
  reasons: string[]
}

// what /api/rank sends, the saved file has the same shape plus the day it was made
export interface TopList {
  made_on?: string
  as_of_date: string
  total: number
  model: RankModel
  top: Pick[]
}

// the saved file also lists every ranked symbol from a to z, with no ranks
interface SavedList extends TopList {
  symbols: string[]
}

// the list that ships inside the page, made by scripts/save_front_page.py. the type is ours and not guessed from
// the file, so a new file from the saturday job can't break the build
export const SAVED = savedFile as unknown as SavedList

export type ListStatus = 'checking' | 'checked' | 'offline'

// the entrance lands symbols on their rows, so the server's list waits until it's over before moving any
let ready: Promise<void> = Promise.resolve()
export const holdListUntil = (p: Promise<void>) => void (ready = p)

// starts on the saved list right away, then swaps in the server's once it answers.
// the server answers 202 while it's still ranking after a cold start, so it gets asked again every 5 seconds
export function useTopList() {
  const [list, setList] = useState<TopList>(SAVED)
  const [status, setStatus] = useState<ListStatus>('checking')

  useEffect(() => {
    let stop = false
    let timer: number | undefined
    let tries = 0
    async function load() {
      try {
        const res = await fetch('/api/rank')
        if (stop) return
        if (res.status === 202 && tries++ < 30) {
          timer = window.setTimeout(load, 5000)
          return
        }
        if (res.status !== 200) return setStatus('offline')
        const live: TopList = await res.json()
        await ready
        if (stop) return
        // a server stuck on old prices never replaces a newer saved list
        if (live.as_of_date >= SAVED.as_of_date) setList(live)
        setStatus('checked')
      } catch {
        if (!stop) setStatus('offline')
      }
    }
    void load()
    return () => {
      stop = true
      window.clearTimeout(timer)
    }
  }, [])

  return { list, status }
}

// the reason most of the list has in common, if there is one, so it can be said once
export function sharedReason(top: Pick[]) {
  const counts = new Map<string, number>()
  for (const r of top.flatMap((s) => s.reasons)) counts.set(r, (counts.get(r) ?? 0) + 1)
  const [reason, count] = [...counts].sort((a, b) => b[1] - a[1])[0] ?? ['', 0]
  return count > top.length / 2 ? { reason, count } : null
}

// "Dec 23, 2026" from "2026-12-23"
export function niceDate(iso: string) {
  return new Date(`${iso}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

// whole days between a list's prices and today
export function daysOld(iso: string, now = new Date()) {
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.max(0, Math.round((today - Date.parse(iso)) / 86_400_000))
}

// "2018 to 2023", or "Jan 2024 to Nov 2026" when it stops partway through a year
export function yearSpan([from, to]: string[]) {
  if (to.slice(5, 7) === '12') return `${from.slice(0, 4)} to ${to.slice(0, 4)}`
  const month = (d: string) => new Date(`${d}T12:00:00`).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
  return `${month(from)} to ${month(to)}`
}

// +29.8% style, and the same thing for a gap in points
export const signed = (n: number) => `${n >= 0 ? '+' : '-'}${Math.abs(n * 100).toFixed(1)}`
export const pct = (n: number) => `${signed(n)}%`

// true when the range has both a loss and a lead in it, so the lead could be luck
export const couldBeLuck = (p: Period) => p.gap_to_spy.low <= 0 && p.gap_to_spy.high >= 0

// the headline for the newest years, worded from the numbers so it can't say more than they do
export function verdict(p: Period) {
  const since = p.dates[0].slice(0, 4)
  if (p.annual_return.mean <= p.spy_annual_return) return `In testing it hasn't beaten SPY since ${since}.`
  return couldBeLuck(p)
    ? `In testing it has beaten SPY since ${since}, but the lead could still be luck.`
    : `In testing it has beaten SPY since ${since}.`
}
