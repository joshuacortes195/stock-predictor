import { couldBeLuck, niceDate, pct, signed, verdict, yearSpan, type Period, type RankModel } from './ranking'

// "2018, 2022 and 2023"
function sentenceList(items: string[]) {
  return items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`
}

// the years nearly every run lost, most of them first
function badYears(periods: Period[], runs: number) {
  const years = periods.flatMap((p) => Object.entries(p.runs_behind_spy))
  const all = years.filter(([, n]) => n === runs).map(([y]) => y)
  const most = years.filter(([, n]) => n < runs && n >= runs * 0.8)
  return [
    ...most.map(([y, n]) => `${n} of ${runs} test runs lost to SPY in ${y}.`),
    ...(all.length ? [`All ${runs} lost to it in ${sentenceList(all)}.`] : []),
  ].join(' ')
}

// the yearly lead over spy as a bar with a line at zero. every bar shares one scale so they can be compared
function LeadRange({ p, min, max }: { p: Period; min: number; max: number }) {
  const at = (n: number) => `${((n - min) / (max - min)) * 100}%`
  const { low, high, gap_per_year } = p.gap_to_spy
  return (
    <div className="mt-2">
      <div className="relative h-4" aria-hidden="true">
        <span className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-ink-faint" style={{ left: at(low), right: `calc(100% - ${at(high)})` }} />
        <span className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-ink" style={{ left: at(0) }} />
        <span className="absolute top-1/2 size-3 -translate-1/2 rounded-full bg-accent" style={{ left: at(gap_per_year) }} />
      </div>
      <p className="text-xs text-ink-mute mt-1">
        Lead over SPY: {signed(gap_per_year)} points a year, 95% range {signed(low)} to {signed(high)}
      </p>
    </div>
  )
}

// how the recipe did in testing, weak spots included
export default function TrackRecord({ model }: { model: RankModel }) {
  const test = model.backtest
  // a new recipe has no results of its own yet, so it gets none
  if (!test) {
    return (
      <section aria-labelledby="record-title">
        <h2 id="record-title" className="text-lg font-semibold mb-1">Does it beat the market?</h2>
        <p className="text-sm text-ink-mute leading-relaxed">
          Unknown. The way this model is built changed after the last full test, so there are no fair results to show for it yet.
          Not investment advice.
        </p>
      </section>
    )
  }

  const newestFirst = [...test.periods].reverse()
  const min = Math.min(0, ...test.periods.map((p) => p.gap_to_spy.low))
  const max = Math.max(0, ...test.periods.map((p) => p.gap_to_spy.high))
  const bad = badYears(newestFirst, test.runs)
  return (
    <section aria-labelledby="record-title">
      <h2 id="record-title" className="text-lg font-semibold mb-1">Does it beat the market?</h2>
      <p className="text-sm leading-relaxed mb-4">{verdict(newestFirst[0])}</p>

      {/* yearly return next to spy for each stretch of years */}
      <div className="space-y-5">
        {newestFirst.map((p) => (
          <div key={p.dates[0]}>
            <h3 className="text-sm text-ink-mute mb-1">{yearSpan(p.dates)}, return a year</h3>
            <dl className="flex gap-8">
              <div>
                <dt className="text-xs text-ink-mute">Top 20, after costs</dt>
                <dd className="text-2xl font-semibold tabular-nums">{pct(p.annual_return.mean)}</dd>
                <dd className="text-xs text-ink-mute tabular-nums">
                  {pct(p.annual_return.low)} to {pct(p.annual_return.high)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-ink-mute">SPY, same dates</dt>
                <dd className="text-2xl font-semibold tabular-nums">{pct(p.spy_annual_return)}</dd>
              </div>
            </dl>
            <LeadRange p={p} min={min} max={max} />
          </div>
        ))}
        <p className="text-xs text-ink-mute">On the bars, the upright line is zero, no lead at all.</p>
      </div>

      {/* the weak spots */}
      <h3 className="font-semibold mt-6 mb-2">Where it falls short</h3>
      <ul className="text-sm leading-relaxed space-y-2 list-disc pl-5 marker:text-ink-mute">
        {test.periods.every(couldBeLuck) && <li>The 95% range for the lead includes zero in both periods, so luck alone could explain it.</li>}
        {bad && <li>{bad}</li>}
        {newestFirst.filter((p) => p.sharpe_over_cash <= p.spy_sharpe_over_cash).map((p) => (
          <li key={p.dates[0]}>
            {yearSpan(p.dates)} was no better than SPY for the risk taken. Its worst drop was{' '}
            {Math.abs(p.max_drawdown * 100).toFixed(0)}%, against {Math.abs(p.spy_max_drawdown * 100).toFixed(0)}% for SPY.
          </li>
        ))}
      </ul>

      {/* what was tested, and that it isn't the exact model behind today's list */}
      <p className="text-xs text-ink-mute leading-relaxed mt-4">
        This tests the recipe, not the exact model behind today's list. It's the average of {test.runs} runs with different random
        seeds on prices through {niceDate(test.tested_on)}, retrained every 26 weeks on older data only. The test held 20 stocks, at
        most 8 from one sector, and kept a stock while it stayed in the top 40. The lead is the average weekly gap times 52, so it
        isn't exactly one return minus the other.
        {model.trained_through && ` Today's model is the same recipe, trained on weeks through ${niceDate(model.trained_through)}.`}
      </p>
      {/* goes away by itself once a model trained on the repaired prices takes over */}
      {model.before_price_repair && (
        <p className="text-sm leading-relaxed mt-3">
          Today's model was trained before I repaired mistakes in the price history. The test used the repaired prices.
        </p>
      )}
      <p className="text-xs text-ink-mute leading-relaxed mt-2">Past results don't promise future ones. Not investment advice.</p>
    </section>
  )
}
