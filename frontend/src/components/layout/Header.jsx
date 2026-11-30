import Clock from './Clock'
import Icon from '../common/Icon'
import { STATUS, useRoute } from '../../context/RouteContext'

/**
 * The header badge reports the dispatch, not the connection.
 *
 * What a dispatcher needs at a glance is whether this emergency has an answer -
 * the backend being reachable is only interesting when it is not, and the
 * status panel below already carries the API and DB indicators.
 */
const DISPATCH_BADGE = {
  [STATUS.IDLE]: {
    label: 'Awaiting location',
    tone: 'bg-white/5 text-slate-300 ring-white/10',
    dot: 'bg-slate-400',
  },
  [STATUS.READY]: {
    label: 'Ready',
    tone: 'bg-fire-500/10 text-fire-300 ring-fire-500/25',
    dot: 'bg-fire-400',
  },
  [STATUS.LOADING]: {
    label: 'Searching',
    tone: 'bg-amber-500/10 text-amber-300 ring-amber-500/25',
    dot: 'bg-amber-400 animate-pulse',
  },
  [STATUS.SUCCESS]: {
    label: 'Route found',
    tone: 'bg-emerald-500/10 text-emerald-300 ring-emerald-500/25',
    dot: 'bg-emerald-400',
  },
  [STATUS.NO_STATION]: {
    label: 'No fire station',
    tone: 'bg-amber-500/10 text-amber-300 ring-amber-500/25',
    dot: 'bg-amber-400',
  },
  [STATUS.ERROR]: {
    label: 'Failed',
    tone: 'bg-emergency-500/15 text-emergency-300 ring-emergency-500/30',
    dot: 'bg-emergency-400',
  },
}

/**
 * The application header.
 *
 * Sticky, and above everything else on the page: the dispatch state has to stay
 * visible while the map or a long station list is scrolled. The stripe along
 * its foot is the one place the brand gradient runs full width.
 */
export default function Header() {
  const { status } = useRoute()
  const badge = DISPATCH_BADGE[status] ?? DISPATCH_BADGE[STATUS.IDLE]

  return (
    <header className="sticky top-0 z-[1100] bg-slate-950 shadow-lg shadow-black/10">
      <div className="mx-auto flex max-w-[1600px] items-center gap-3 px-4 py-3 sm:px-6">
        <span className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-emergency-500 to-fire-600 text-white shadow-md shadow-emergency-900/40 ring-1 ring-inset ring-white/15">
          <Icon name="fire" className="h-5 w-5" title="FireRoute" />
        </span>

        <div className="min-w-0">
          <h1 className="truncate text-base font-extrabold uppercase tracking-[0.08em] text-white sm:text-lg">
            Fire<span className="text-fire-500">Route</span>
          </h1>
          <p className="truncate text-[11px] font-medium text-slate-400">
            Fire &amp; Rescue Command · Route Optimizer
          </p>
        </div>

        <div className="ml-auto flex items-center gap-3">
          <span
            className={`inline-flex shrink-0 items-center gap-2 rounded-full px-3 py-1 text-[11px] font-semibold tracking-wide ring-1 ring-inset ${badge.tone}`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${badge.dot}`} aria-hidden="true" />
            {badge.label}
          </span>
          <Clock />
        </div>
      </div>

      <div
        className="h-[3px] bg-gradient-to-r from-emergency-700 via-emergency-500 to-fire-400"
        aria-hidden="true"
      />
    </header>
  )
}
