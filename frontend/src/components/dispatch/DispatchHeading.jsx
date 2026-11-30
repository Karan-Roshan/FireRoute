import { useLocation } from '../../context/LocationContext'
import { STATUS, useRoute } from '../../context/RouteContext'

/**
 * The page title, with the three steps of a dispatch.
 *
 * The steps follow real state rather than decorating the page: a location
 * completes the first, a found route the second, and only then is the crew
 * ready to send.
 */
export default function DispatchHeading() {
  const { hasLocation } = useLocation()
  const { status } = useRoute()
  const routed = status === STATUS.SUCCESS

  const steps = [
    { label: 'Locate incident', done: hasLocation, active: !hasLocation },
    { label: 'Find route', done: routed, active: hasLocation && !routed },
    { label: 'Dispatch crew', done: false, active: routed },
  ]

  return (
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-emergency-600">
          Fire &amp; Rescue Operations
        </p>
        <h2 className="mt-1 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-[28px]">
          Dispatch Console
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Locate the incident, route the nearest ready station, and send the crew.
        </p>
      </div>

      <ol className="flex flex-wrap items-center gap-1.5" aria-label="Dispatch progress">
        {steps.map((step, index) => (
          <li key={step.label} className="flex items-center gap-1.5">
            {index > 0 && <span className="h-px w-4 bg-slate-300" aria-hidden="true" />}
            <span
              aria-current={step.active ? 'step' : undefined}
              className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-semibold ring-1 ring-inset transition ${
                step.done
                  ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                  : step.active
                    ? 'bg-white text-slate-900 shadow-sm ring-fire-300'
                    : 'bg-transparent text-slate-400 ring-slate-200'
              }`}
            >
              <span
                className={`flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold ${
                  step.done
                    ? 'bg-emerald-500 text-white'
                    : step.active
                      ? 'bg-gradient-to-br from-emergency-600 to-fire-500 text-white'
                      : 'bg-slate-200 text-slate-500'
                }`}
              >
                {step.done ? '✓' : index + 1}
              </span>
              {step.label}
            </span>
          </li>
        ))}
      </ol>
    </div>
  )
}
