import { useState } from 'react'
import { ErrorState, IdleState, LoadingState, NoResultState } from '../common/SectionStates'
import RejectedList from './RejectedList'
import { ALGORITHM_FULL_FORM } from '../../constants/algorithms'

/** Providers are reported by short machine names; spell out the ones we know. */
const ROUTE_SOURCE_FULL_FORM = { osrm: 'Open Source Routing Machine (OSRM)' }
import { STATUS, useRoute } from '../../context/RouteContext'

/**
 * The answer: which station, how far, how long, and on what basis.
 *
 * The figures sit beside the station that earned them, and "Show route
 * details" opens what the selection actually weighed - how many were
 * considered, how many qualified, how far the fire truck is from a road. A
 * dispatcher who cannot see why will not trust the answer under pressure.
 */
export default function RouteResultSection() {
  const { result, error, status, findRoute } = useRoute()

  const [showDetails, setShowDetails] = useState(false)

  const station = result?.selectedStation
  return (
    <section className="card">
      <div className="flex items-baseline justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
        <h2 className="card-title">Route Result</h2>
        {status === STATUS.SUCCESS && (
          <span
            className={`rounded-md px-2 py-0.5 text-[10px] font-semibold tracking-wide ring-1 ring-inset ${
              result.followsRealRoads
                ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                : 'bg-amber-50 text-amber-700 ring-amber-200'
            }`}
            title={
              result.followsRealRoads
                ? 'Polyline is surveyed road geometry'
                : 'Routing provider unavailable — drawn along the modelled grid'
            }
          >
            {result.followsRealRoads ? 'Real roads' : 'Approximate'}
          </span>
        )}
      </div>

      <div className="card-body">
        {status === STATUS.IDLE && <IdleState>Set the location to begin.</IdleState>}
        {status === STATUS.READY && (
          <IdleState>Press “Find Best Route” to choose a destination.</IdleState>
        )}
        {status === STATUS.LOADING && <LoadingState lines={4} label="Finding the best route" />}
        {status === STATUS.NO_STATION && (
          <NoResultState title="No fire station can respond" detail={error.message} />
        )}
        {status === STATUS.ERROR && (
          <ErrorState message={error.message} code={error.code} onRetry={findRoute} />
        )}

        {status === STATUS.SUCCESS && station && (
          <div className="animate-rise-in">
            <p className="text-[10px] font-semibold tracking-wide text-slate-500">
              Selected fire station
            </p>
            <h3 className="mt-1 text-xl font-bold leading-tight text-slate-900">
              {station.name}
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">{station.address}</p>

            <div className="mt-4 grid grid-cols-3 gap-2">
              <div className="stat">
                <p className="stat-label">Distance</p>
                <p className="stat-value">
                  {result.distance}
                  <span className="ml-1 text-xs font-medium text-slate-500">km</span>
                </p>
              </div>
              <div className="stat">
                {/* Spelled out beside the abbreviation: "ETA" is obvious to a
                    dispatcher and not to everyone who will see this screen. */}
                <p className="stat-label">
                  ETA
                  <span className="ml-1 font-normal tracking-normal text-slate-400">
                    (Estimated Time of Arrival)
                  </span>
                </p>
                <p className="stat-value">
                  {result.estimatedTime}
                  <span className="ml-1 text-xs font-medium text-slate-500">min</span>
                </p>
              </div>
              <div className="stat">
                <p className="stat-label">Algorithm</p>
                <p className="stat-value">
                  {result.algorithm}
                  {ALGORITHM_FULL_FORM[result.algorithm] && (
                    <span className="ml-1 text-xs font-medium text-slate-500">
                      ({ALGORITHM_FULL_FORM[result.algorithm]})
                    </span>
                  )}
                </p>
              </div>
            </div>

            <div className="mt-3">
              <div className="flex items-center justify-between rounded-lg border border-info-200 bg-info-50 px-3 py-2 text-info-800">
                <span className="text-xs font-medium">Fire trucks available</span>
                <span className="text-sm font-bold tabular-nums">{station.availableTrucks}</span>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setShowDetails((open) => !open)}
              className="mt-3 text-[11px] font-medium text-slate-500 underline underline-offset-2 hover:text-slate-700"
            >
              {showDetails ? 'Hide route details' : 'Show route details'}
            </button>

            {showDetails && (
              <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 rounded-lg bg-slate-50 px-3 py-2.5 text-[11px] sm:grid-cols-3">
                {[
                  ['Geometry source', ROUTE_SOURCE_FULL_FORM[result.routeSource?.toLowerCase()] ?? result.routeSource],
                  ['Route points', result.routeCoordinates.length],
                  ['Stations considered', result.considered],
                  ['Suitable', result.candidateCount],
                  ['Ruled out', result.rejectedCount],
                  ['Fire to road', `${result.incidentLocation.snappedToRoadKm} km`],
                ].map(([label, value]) => (
                  <div key={label} className="flex justify-between gap-2">
                    <dt className="text-slate-500">{label}</dt>
                    <dd className="font-medium tabular-nums text-slate-800">{value}</dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
        )}

        {/* Shown after a success and after a failure alike: why the others were
            not chosen is part of the answer either way. */}
        <RejectedList items={result?.rejectedStations ?? []} />
      </div>
    </section>
  )
}
