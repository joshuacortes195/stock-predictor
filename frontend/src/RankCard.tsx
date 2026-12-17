import { useEffect, useState } from 'react'
import { SkeletonLines, SkeletonSwap } from './ui'

// one backtest's headline numbers, from the ranker's metrics
interface Perf {
  annual_return: number
  max_drawdown: number
  sharpe: number
}

interface RankResponse {
  as_of_date: string
  total: number
  in_universe: boolean
  rank?: number
  percentile?: number
  sector?: string
  reasons?: string[]
  model: { trained_through: string | null; holdout?: { portfolio: Perf; spy?: Perf; date_range: string[] } }
}

const pct = (n: number) => `${n >= 0 ? '+' : ''}${(n * 100).toFixed(0)}%`

// where this stock ranks against the whole s&p 500 for the coming week
export default function RankCard({ ticker }: { ticker: string }) {
  const [data, setData] = useState<RankResponse | null>(null)
  const [warming, setWarming] = useState(false)
  const [failed, setFailed] = useState(false)

  // asks for the rank, and keeps asking every 5 seconds while the server is still ranking after a cold start
  useEffect(() => {
    let stop = false
    let timer: number | undefined
    let tries = 0
    setData(null)
    setFailed(false)
    async function load() {
      try {
        const res = await fetch(`/api/rank?ticker=${encodeURIComponent(ticker)}`)
        if (stop) return
        if (res.status === 202 && tries++ < 30) {
          setWarming(true)
          timer = window.setTimeout(load, 5000)
          return
        }
        setWarming(false)
        if (!res.ok) return setFailed(true)
        setData(await res.json())
      } catch {
        if (!stop) setFailed(true)
      }
    }
    void load()
    return () => {
      stop = true
      window.clearTimeout(timer)
    }
  }, [ticker])

  if (failed) return null

  const hold = data?.model.holdout
  return (
    <div className="rounded-2xl bg-card p-6" aria-live="polite">
      <div className="flex items-baseline justify-between gap-3 flex-wrap mb-3">
        <h2 className="font-semibold">This week's rank</h2>
        {data && <span className="text-sm text-ink-mute">as of {data.as_of_date}</span>}
      </div>

      {/* status line while it loads, kept outside the skeleton so screen readers hear it */}
      {!data && (
        <p className="text-sm text-ink-mute mb-3">
          {warming ? 'Ranking all S&P 500 stocks, this takes about a minute after the server wakes up…' : 'Loading…'}
        </p>
      )}

      {/* the body swaps from lines to the rank once it's in */}
      <SkeletonSwap loading={!data} skeleton={<SkeletonLines lines={3} />}>
        {data && !data.in_universe && (
          <p className="text-sm text-ink-mute leading-relaxed">
            {ticker} isn't in the S&P 500, so it isn't part of the weekly ranking. The direction calls below still work for it.
          </p>
        )}

        {data?.in_universe && data.rank != null && data.percentile != null && (
          <>
            <div className="flex items-baseline gap-3 mb-1">
              <span className={`text-4xl font-bold font-mono ${data.percentile >= 0.9 ? 'text-up' : data.percentile <= 0.1 ? 'text-down' : ''}`}>
                #{data.rank}
              </span>
              <span className="text-ink-mute tabular-nums">
                of {data.total} · top {Math.max(1, Math.round((1 - data.percentile) * 100 + 0.5))}%
              </span>
            </div>
            <p className="text-xs text-ink-mute mb-4">
              {data.rank <= 20 ? 'In the top 20, the group the model would hold this week.' : 'Ranked against every other S&P 500 stock for the coming week.'}
            </p>
            {data.reasons && data.reasons.length > 0 && (
              <ul className="text-sm space-y-1 mb-4">
                {data.reasons.map((r) => (
                  <li key={r} className="flex gap-2">
                    <span className="text-up" aria-hidden="true">↑</span>
                    {r}
                  </li>
                ))}
              </ul>
            )}
          </>
        )}

        {data && hold && (
          <p className="text-xs text-ink-mute leading-relaxed">
            Backtest on {hold.date_range[0].slice(0, 4)}–{hold.date_range[1].slice(0, 4)}, data the model never trained on: holding the top 20 each week returned{' '}
            {pct(hold.portfolio.annual_return)} a year after trading costs vs {hold.spy ? pct(hold.spy.annual_return) : 'n/a'} for SPY, with a worst drop of {pct(hold.portfolio.max_drawdown)}.
            Past results don't promise future ones. Not financial advice.
          </p>
        )}
      </SkeletonSwap>
    </div>
  )
}
