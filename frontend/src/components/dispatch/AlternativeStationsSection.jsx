import { IdleState } from '../common/SectionStates'
import { STATUS, useRoute } from '../../context/RouteContext'
import { formatEnumLabel } from '../../utils/formatters'

const STATUS_TONE = {
  ACTIVE: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  FULL: 'bg-amber-50 text-amber-700 ring-amber-200',
  INACTIVE: 'bg-slate-100 text-slate-500 ring-slate-200',
}

/**
 * The stations that came second.
 *
 * Shown because a selection nobody can see behind is a selection nobody trusts:
 * the runners-up, their figures and their order are what make the chosen
 * station look reasoned rather than arbitrary.
 *
 * Their distances and times are graph estimates - only the selected route is
 * measured against real streets - which is said below the list rather than left
 * for someone to infer from the numbers not quite matching.
 */
export default function AlternativeStationsSection() {
  const { result, status } = useRoute()
  const alternatives = result?.alternativeStations ?? []

  return (
    <section className="card">
      <div className="flex items-baseline justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
        <h2 className="card-title">Alternative Fire Stations</h2>
        {alternatives.length > 0 && (
          <span className="text-[11px] text-slate-500">{alternatives.length} ranked</span>
        )}
      </div>

      <div className="card-body">
        {status !== STATUS.SUCCESS && (
          <IdleState>Alternatives appear once a route is found.</IdleState>
        )}

        {status === STATUS.SUCCESS && alternatives.length === 0 && (
          <IdleState>No other fire station can respond to this fire.</IdleState>
        )}

        {status === STATUS.SUCCESS && alternatives.length > 0 && (
          <>
            <ul className="space-y-1.5">
              {alternatives.map((alternative, index) => {
                const station = alternative.station

                return (
                  <li
                    key={station.id}
                    className="flex animate-rise-in flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-slate-200 bg-white px-3 py-2"
                    style={{ animationDelay: `${index * 35}ms` }}
                  >
                    {/* Numbered from 2: the selected station is 1, and it is
                        on screen directly above this list. */}
                    <span className="shrink-0 text-[11px] font-semibold tabular-nums text-slate-400">
                      {index + 2}
                    </span>

                    <div className="min-w-0 flex-1">
                      <p className="flex flex-wrap items-center gap-1.5">
                        <span className="truncate text-xs font-medium text-slate-900">
                          {station.name}
                        </span>
                        <span
                          className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium ring-1 ring-inset ${
                            STATUS_TONE[station.status] ?? STATUS_TONE.INACTIVE
                          }`}
                        >
                          {formatEnumLabel(station.status)}
                        </span>
                      </p>
                      <p className="mt-0.5 text-[11px] tabular-nums text-slate-500">
                        {alternative.distance} km
                        <span className="mx-1.5 text-slate-300">|</span>
                        {alternative.estimatedTime} min
                        <span className="mx-1.5 text-slate-300">|</span>
                        {station.availableTrucks} {station.availableTrucks === 1 ? 'truck' : 'trucks'}
                      </p>
                    </div>
                  </li>
                )
              })}
            </ul>

            <p className="mt-2 text-[11px] leading-relaxed text-slate-400">
              Alternative figures are graph estimates — only the selected route is
              measured against real streets.
            </p>
          </>
        )}
      </div>
    </section>
  )
}
