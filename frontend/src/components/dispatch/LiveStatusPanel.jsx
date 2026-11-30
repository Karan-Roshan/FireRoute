import { useLocation } from '../../context/LocationContext'
import { STATUS, useRoute } from '../../context/RouteContext'
import { TRIP, useTracking } from '../../context/TrackingContext'
import useHealthCheck from '../../hooks/useHealthCheck'
import { formatEnumLabel } from '../../utils/formatters'

const DISPATCH = {
  [STATUS.IDLE]: { label: 'Awaiting location', tone: 'bg-slate-100 text-slate-600', dot: 'bg-slate-400' },
  [STATUS.READY]: { label: 'Ready', tone: 'bg-info-50 text-info-700', dot: 'bg-info-500' },
  [STATUS.LOADING]: { label: 'Searching', tone: 'bg-amber-50 text-amber-700', dot: 'bg-amber-500 animate-pulse' },
  [STATUS.SUCCESS]: { label: 'Route found', tone: 'bg-emerald-50 text-emerald-700', dot: 'bg-emerald-500' },
  [STATUS.NO_STATION]: { label: 'No fire station', tone: 'bg-amber-50 text-amber-800', dot: 'bg-amber-500' },
  [STATUS.ERROR]: { label: 'Failed', tone: 'bg-emergency-50 text-emergency-700', dot: 'bg-emergency-500' },
}

function Row({ label, children }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-slate-100 py-2 last:border-0">
      <dt className="shrink-0 text-xs text-slate-500">{label}</dt>
      <dd className="min-w-0 truncate text-right text-xs font-medium text-slate-900">
        {children}
      </dd>
    </div>
  )
}

/**
 * Live emergency status: the dispatch state, the assigned vehicle and where it
 * is now.
 *
 * The tracking controls live here rather than in their own panel because they
 * answer the same question the status does — what is happening right now.
 */
export default function LiveStatusPanel() {
  const { sourceLatitude, sourceLongitude, sourceAddress, hasLocation } = useLocation()
  const { status, result, crew } = useRoute()
  const { trip, tracking, canTrack, start, stop, progress, remainingKm, remainingMinutes } =
    useTracking()
  const { health } = useHealthCheck()
  // Truck, driver and contact exist only once a route has been found - before
  // that no crew has been dispatched.
  const truck = crew?.truck ?? '—'

  const dispatch = DISPATCH[status]

  const locationText = hasLocation
    ? sourceAddress || `${sourceLatitude.toFixed(5)}, ${sourceLongitude.toFixed(5)}`
    : 'Not set'

  return (
    <section className="card">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3 sm:px-5">
        <h2 className="card-title">Live Emergency Status</h2>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold tracking-wide ${dispatch.tone}`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${dispatch.dot}`} aria-hidden="true" />
          {dispatch.label}
        </span>
      </div>

      <div className="card-body">
        <dl>
          <Row label="Fire truck">{truck}</Row>
          <Row label="Driver">{crew?.driver ?? '—'}</Row>
          <Row label="Contact">
            {crew ? <span className="font-mono tabular-nums">{crew.contact}</span> : '—'}
          </Row>
          <Row label="Location">
            <span title={locationText}>{locationText}</span>
          </Row>
          <Row label="Destination">{result?.selectedStation?.name ?? '—'}</Row>
          {tracking && (
            <>
              <Row label="Truck status">
                <span className={trip === TRIP.ARRIVED ? 'text-emerald-700' : 'text-fire-700'}>
                  {trip === TRIP.ARRIVED ? 'On scene' : 'En route to fire'}
                </span>
              </Row>
              <Row label="Remaining">{`${remainingKm.toFixed(2)} km`}</Row>
              <Row label="ETA (Estimated Time of Arrival)">
                {trip === TRIP.ARRIVED ? 'Arrived' : `${remainingMinutes.toFixed(1)} min`}
              </Row>
            </>
          )}
        </dl>

        {tracking && (
          <div className="mt-3">
            <div className="mb-1 flex justify-between text-[10px] font-medium tracking-wide text-slate-500">
              <span>Station → Fire</span>
              <span className="tabular-nums">{Math.round(progress * 100)}%</span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className={`h-full rounded-full ${
                  trip === TRIP.ARRIVED
                    ? 'bg-emerald-500'
                    : 'bg-gradient-to-r from-emergency-600 to-fire-500'
                }`}
                style={{ width: `${Math.round(progress * 100)}%` }}
              />
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={trip === TRIP.EN_ROUTE ? stop : start}
          disabled={!canTrack}
          title={canTrack ? undefined : 'Find a route first'}
          className={`mt-4 w-full rounded-lg px-4 py-2.5 text-sm font-semibold shadow-sm transition disabled:cursor-not-allowed disabled:opacity-50 ${
            trip === TRIP.EN_ROUTE
              ? 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
              : 'bg-slate-900 text-white hover:bg-slate-800'
          }`}
        >
          {trip === TRIP.EN_ROUTE
            ? 'Stop live tracking'
            : trip === TRIP.ARRIVED
              ? 'Replay live tracking'
              : 'Start live tracking'}
        </button>

        {trip === TRIP.ARRIVED && (
          <p className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-[11px] font-medium text-emerald-800">
            {truck} has arrived at the fire location.
          </p>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-slate-100 pt-2.5 text-[10px] text-slate-500">
          <span className="inline-flex items-center gap-1">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                health?.status === 'UP' ? 'bg-emerald-500' : 'bg-emergency-500'
              }`}
              aria-hidden="true"
            />
            Application Programming Interface (API) {formatEnumLabel(health?.status) || '—'}
          </span>
          <span className="inline-flex items-center gap-1">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                health?.database === 'UP' ? 'bg-emerald-500' : 'bg-emergency-500'
              }`}
              aria-hidden="true"
            />
            Database (DB) {formatEnumLabel(health?.database) || '—'}
          </span>
        </div>
      </div>
    </section>
  )
}
