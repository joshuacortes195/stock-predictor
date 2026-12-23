import type { Ref } from 'react'
import { daysOld, niceDate, verdict, type ListStatus, type TopList } from './ranking'

// after this many days a list isn't this week's anymore
const WEEK = 7

// the line under the heading that says where the list came from
function statusText(list: TopList, status: ListStatus) {
  const copy = list.made_on ? `saved copy from ${niceDate(list.made_on)}` : 'last list the server sent'
  if (status === 'checking') return `This is the ${copy}. Checking the server for newer prices…`
  if (status === 'offline') return `The server didn't answer, so this is the ${copy}.`
  return 'Checked with the server just now.'
}

// this week's 20 highest ranked stocks, each row opens that stock
export default function TopTwenty({ list, status, onPick, headingRef }: {
  list: TopList
  status: ListStatus
  onPick: (ticker: string) => void
  headingRef: Ref<HTMLHeadingElement>
}) {
  const age = daysOld(list.as_of_date)
  const old = age > WEEK
  const periods = list.model.backtest?.periods
  return (
    <section aria-labelledby="top-title">
      {/* focus lands here when you come back from a stock */}
      <h2 id="top-title" ref={headingRef} tabIndex={-1} className="text-lg font-semibold mb-1 focus:outline-none">
        {old ? `The top 20 from ${niceDate(list.as_of_date)}` : "This week's top 20"}
      </h2>
      <p className="text-sm text-ink-mute leading-relaxed">
        The highest ranked of {list.total} S&amp;P 500 stocks, from closing prices through {niceDate(list.as_of_date)}. Under each
        name is what helped its rank the most.
      </p>
      <p role="status" className="text-sm text-ink-mute leading-relaxed mb-3">{statusText(list, status)}</p>

      {/* on a phone the results are below the whole list, so the short version goes here too */}
      {periods && <p className="lg:hidden text-sm leading-relaxed mb-3">{verdict(periods[periods.length - 1])} Not investment advice.</p>}

      {/* says it plainly when the list is out of date */}
      {old && (
        <p className="rounded-lg bg-down-bg text-down px-4 py-3 mb-3 text-sm leading-relaxed">
          This list is {age} days old. Prices have moved since, so it isn't this week's ranking.
        </p>
      )}

      <ol className="rounded-2xl bg-card overflow-hidden">
        {list.top.map((s) => (
          <li key={s.ticker}>
            <button
              type="button"
              onClick={() => onPick(s.ticker)}
              className="w-full min-h-14 px-3 sm:px-4 py-2 flex items-center gap-3 text-left cursor-pointer
                         hover:bg-card-2 focus-visible:-outline-offset-2 transition-colors duration-150"
            >
              <span className="w-6 shrink-0 text-right font-mono tabular-nums text-sm text-ink-mute">{s.rank}</span>
              <span className="w-14 shrink-0 font-mono font-semibold">{s.ticker}</span>
              {/* the company, and the thing that pushed its rank up the most */}
              <span className="flex-1 min-w-0">
                <span className="block text-sm truncate">{s.name}</span>
                {s.reasons[0] && <span className="block text-xs text-ink-mute">{s.reasons[0]}</span>}
              </span>
              <span className="hidden sm:block shrink-0 text-xs text-ink-mute">{s.sector}</span>
            </button>
          </li>
        ))}
      </ol>
    </section>
  )
}
