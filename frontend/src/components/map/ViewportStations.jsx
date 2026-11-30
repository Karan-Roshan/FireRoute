import { useCallback, useEffect, useRef, useState } from 'react'
import { Marker, Popup, useMap, useMapEvents } from 'react-leaflet'
import { fireStationApi } from '../../api/fireStationApi'
import { candidateStationIcon, rejectedStationIcon } from './markers'
import { formatEnumLabel } from '../../utils/formatters'

/** Wait after panning stops before fetching, so a drag is one request not fifty. */
const DEBOUNCE_MS = 350

/** More pins than this is unreadable, and the browser starts to struggle. */
const LIMIT = 250

/**
 * Loads station markers for whatever is on screen, and reloads as the map moves.
 *
 * A viewport query rather than the full list: the country holds thousands of
 * stations, and drawing all of them would neither render nor mean anything.
 * The count is reported upward so the map can say when it is showing a subset —
 * a truncated map that does not admit it is worse than no map.
 *
 * @param {{
 *   excludeIds?: number[],
 *   onCountChange?: (counts: {total: number, returned: number, truncated: boolean}) => void,
 * }} props
 */
export default function ViewportStations({ excludeIds = [], onCountChange }) {
  const map = useMap()
  const [stations, setStations] = useState([])

  const timer = useRef(null)
  const request = useRef(0)

  // Held in a ref so a new array identity each render does not restart the
  // fetch cycle; the values are only read when a response arrives.
  const excluded = useRef(excludeIds)
  excluded.current = excludeIds
  const report = useRef(onCountChange)
  report.current = onCountChange

  const load = useCallback(async () => {
    if (!map) return

    const bounds = map.getBounds()
    const id = ++request.current

    try {
      const response = await fireStationApi.inViewport({
        minLatitude: bounds.getSouth(),
        maxLatitude: bounds.getNorth(),
        minLongitude: bounds.getWest(),
        maxLongitude: bounds.getEast(),
        limit: LIMIT,
      })

      // A pan that finished later must not be overwritten by one that started
      // earlier and answered slowly.
      if (id !== request.current) return

      const data = response.data
      setStations(data.stations ?? [])
      report.current?.({
        total: data.total ?? 0,
        returned: data.returned ?? (data.stations?.length ?? 0),
        truncated: Boolean(data.truncated),
      })
    } catch {
      // The markers are context, not the answer. A failed viewport fetch leaves
      // the route and its stations on the map rather than blanking it.
      if (id === request.current) setStations([])
    }
  }, [map])

  const schedule = useCallback(() => {
    if (timer.current) clearTimeout(timer.current)
    timer.current = setTimeout(load, DEBOUNCE_MS)
  }, [load])

  useMapEvents({ moveend: schedule, zoomend: schedule })

  useEffect(() => {
    load()
    return () => {
      if (timer.current) clearTimeout(timer.current)
    }
  }, [load])

  return (
    <>
      {stations
        // The route's own stations are drawn by the map itself, in colours that
        // say which is which; a second generic pin on top of them would hide that.
        .filter((station) => !excluded.current.includes(station.id))
        .map((station) => (
          <Marker
            key={station.id}
            position={[station.latitude, station.longitude]}
            icon={station.isSuitable ? candidateStationIcon : rejectedStationIcon}
          >
            <Popup>
              <p className="text-xs font-semibold text-slate-900">{station.name}</p>
              {(station.city || station.state) && (
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {[station.city, station.state].filter(Boolean).join(', ')}
                </p>
              )}

              <dl className="mt-1.5 space-y-0.5 text-[11px]">
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">Fire trucks available</dt>
                  <dd className="font-medium text-slate-900">{station.availableTrucks}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">Status</dt>
                  <dd className="text-slate-800">{formatEnumLabel(station.status)}</dd>
                </div>
              </dl>

              <p className="mt-2 flex flex-wrap gap-1">
                <span
                  className={`text-[11px] font-semibold uppercase tracking-wide ${
                    station.isSuitable ? 'text-emerald-700' : 'text-slate-400'
                  }`}
                >
                  {station.isSuitable ? 'Suitable' : 'Not suitable'}
                </span>
              </p>
            </Popup>
          </Marker>
        ))}
    </>
  )
}
