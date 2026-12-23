import { useEffect, useState } from 'react'
import { couldBeLuck, niceDate, pct, yearSpan, type RankModel } from './ranking'
import { SkeletonLines, SkeletonSwap } from './ui'

interface RankResponse {
  as_of_date: string
  total: number
  in_universe: boolean
  rank?: number
  percentile?: number
  sector?: string
  reasons?: string[]
  model: RankModel
}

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

  // the newest stretch of the test, the whole thing is on the front page
  const test = data?.model.backtest
  const recent = test?.periods[test.periods.length - 1]
  return (
    <div className="rounded-2xl bg-card p-6" aria-live="polite">
      <div className="flex items-baseline justify-between gap-3 flex-wrap mb-3">
        <h2 className="font-semibold">This week's rank</h2>
        {data && <span className="text-sm text-ink-mute">as of {niceDate(data.as_of_date)}</span>}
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
              {data.rank <= 20 ? "In this week's top 20." : 'Ranked against every other S&P 500 stock for the coming week.'}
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

        {test && recent && (
          <p className="text-xs text-ink-mute leading-relaxed">
            Tested over {yearSpan(recent.dates)}, holding a top 20 built this way returned {pct(recent.annual_return.mean)} a year after
            costs (the average of {test.runs} runs) against {pct(recent.spy_annual_return)} for SPY.
            {couldBeLuck(recent) && ' That lead could still be luck.'} Not investment advice.
          </p>
        )}
      </SkeletonSwap>
    </div>
  )
}
