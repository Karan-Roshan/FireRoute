import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { haversineKm } from '../utils/coordinates'
import { useRoute } from './RouteContext'

/**
 * Live tracking: the selected station's truck driving to the fire.
 *
 * The route the search returns runs from the fire to the station, so the trip
 * follows it in reverse. The drive is simulated rather than read from a GPS
 * unit - a dispatcher's own position says nothing about the truck - and it is
 * played faster than real time so it can be watched: about four seconds per
 * minute of real ETA, within `MIN_` and `MAX_PLAYBACK_MS`. Remaining distance
 * and time are still reported in real-world terms.
 */
const TrackingContext = createContext(null)

export const TRIP = {
  IDLE: 'IDLE',
  EN_ROUTE: 'EN_ROUTE',
  ARRIVED: 'ARRIVED',
}

const PLAYBACK_MS_PER_ETA_MINUTE = 4000
const MIN_PLAYBACK_MS = 15000
const MAX_PLAYBACK_MS = 60000
// Ten position updates a second: smooth enough to read as driving, without
// re-rendering the map on every animation frame.
const TICK_MS = 100

/** The reversed route with the distance covered at each of its points. */
function measure(routeCoordinates) {
  const path = [...routeCoordinates].reverse()
  const cumulative = [0]
  for (let i = 1; i < path.length; i += 1) {
    const [lat1, lng1] = path[i - 1]
    const [lat2, lng2] = path[i]
    cumulative.push(cumulative[i - 1] + haversineKm(lat1, lng1, lat2, lng2))
  }
  return { path, cumulative, length: cumulative[cumulative.length - 1] }
}

/** The point `progress` (0-1) of the way along a measured path, and its index. */
function pointAt({ path, cumulative, length }, progress) {
  if (length === 0) return { point: path[path.length - 1], index: path.length - 1 }
  const target = progress * length
  let i = 1
  while (i < cumulative.length - 1 && cumulative[i] < target) i += 1
  const span = cumulative[i] - cumulative[i - 1] || 1
  const t = Math.min(1, Math.max(0, (target - cumulative[i - 1]) / span))
  const [lat1, lng1] = path[i - 1]
  const [lat2, lng2] = path[i]
  return { point: [lat1 + (lat2 - lat1) * t, lng1 + (lng2 - lng1) * t], index: i }
}

export function TrackingProvider({ children }) {
  const { result } = useRoute()

  const [trip, setTrip] = useState(TRIP.IDLE)
  const [progress, setProgress] = useState(0)
  const timer = useRef(null)

  const route = useMemo(
    () => ((result?.routeCoordinates?.length ?? 0) >= 2 ? measure(result.routeCoordinates) : null),
    [result],
  )

  const canTrack = Boolean(result?.selectedStation && route)

  const clear = useCallback(() => {
    if (timer.current) clearInterval(timer.current)
    timer.current = null
  }, [])

  const stop = useCallback(() => {
    clear()
    setTrip(TRIP.IDLE)
    setProgress(0)
  }, [clear])

  const start = useCallback(() => {
    if (!canTrack) return
    clear()
    const eta = result.estimatedTime ?? 0
    const duration = Math.min(
      MAX_PLAYBACK_MS,
      Math.max(MIN_PLAYBACK_MS, eta * PLAYBACK_MS_PER_ETA_MINUTE),
    )
    const startedAt = Date.now()
    setProgress(0)
    setTrip(TRIP.EN_ROUTE)

    timer.current = setInterval(() => {
      const next = Math.min(1, (Date.now() - startedAt) / duration)
      setProgress(next)
      if (next >= 1) {
        clear()
        setTrip(TRIP.ARRIVED)
      }
    }, TICK_MS)
  }, [canTrack, clear, result])

  // A new search replaces the route, so a truck still driving the old one would
  // be showing a trip nobody is making.
  useEffect(() => stop, [result, stop])

  const position = useMemo(() => {
    if (trip === TRIP.IDLE || !route) return null
    return pointAt(route, progress)
  }, [trip, route, progress])

  // The route split at the truck: what it has driven, and what is left.
  const driven = useMemo(
    () => (position ? [...route.path.slice(0, position.index), position.point] : []),
    [route, position],
  )
  const remaining = useMemo(
    () => (position ? [position.point, ...route.path.slice(position.index)] : []),
    [route, position],
  )

  const left = 1 - progress
  const value = useMemo(
    () => ({
      trip,
      tracking: trip !== TRIP.IDLE,
      canTrack,
      start,
      stop,
      progress,
      truckPosition: position?.point ?? null,
      driven,
      remaining,
      remainingKm: result ? Math.max(0, (result.distance ?? 0) * left) : null,
      remainingMinutes: result ? Math.max(0, (result.estimatedTime ?? 0) * left) : null,
    }),
    [trip, canTrack, start, stop, progress, position, driven, remaining, result, left],
  )

  return <TrackingContext.Provider value={value}>{children}</TrackingContext.Provider>
}

/** Reads the shared tracking state. Throws if used outside the provider. */
export function useTracking() {
  const context = useContext(TrackingContext)
  if (context === null) {
    throw new Error('useTracking must be used within a TrackingProvider')
  }
  return context
}

export default TrackingContext
