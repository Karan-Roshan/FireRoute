import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { routingApi } from '../api/routingApi'
import { useLocation } from './LocationContext'
import { randomCrew, truckFor } from '../utils/crew'

/**
 * The dispatch state for the whole page: the emergency inputs, the result, and
 * which of the four UI states every section should render.
 *
 * A context because the sections are siblings that must never disagree — the
 * map, the selected-station panel, the alternatives table and the status
 * banner all describe one dispatch, and none of them should re-run the search
 * to find out about it.
 */
const RouteContext = createContext(null)

/** The four states each section renders, plus the two that precede a search. */
export const STATUS = {
  IDLE: 'IDLE',
  READY: 'READY',
  LOADING: 'LOADING',
  SUCCESS: 'SUCCESS',
  NO_STATION: 'NO_STATION',
  ERROR: 'ERROR',
}

/** Failures that mean "nothing suitable", as opposed to something going wrong. */
const NO_STATION_CODES = new Set([
  'NO_STATIONS_IN_RANGE',
  'NO_SUITABLE_STATION',
  'NO_REACHABLE_STATION',
])

const MESSAGES = {
  NO_STATIONS_IN_RANGE:
    'No fire stations within range of this location. Check the location is right.',
  NO_SUITABLE_STATION:
    'Fire stations were found nearby, but none can respond right now — the reasons are listed below.',
  NO_REACHABLE_STATION:
    'Fire stations that can respond were found, but no road route reaches any of them.',
  UNKNOWN_ALGORITHM: 'That routing algorithm is not available.',
  VALIDATION_FAILED: 'The fire location or emergency details are not valid.',
  INTERNAL_ERROR: 'The routing service failed. Try again in a moment.',
}

/** The algorithm a fresh session starts with, and the one Reset restores. */
export const DEFAULT_ALGORITHM = 'AUTOMATIC'

export function RouteProvider({ children }) {
  const { sourceLatitude, sourceLongitude, hasLocation } = useLocation()

  const [priority, setPriority] = useState('CRITICAL')
  const [algorithm, setAlgorithm] = useState(DEFAULT_ALGORITHM)

  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [rejected, setRejected] = useState([])
  const [loading, setLoading] = useState(false)
  // Driver and contact for the found route. Drawn once per result, so they hold
  // still while it is on screen and change with the next search.
  const [crew, setCrew] = useState(null)
  // Trucks dispatched this session: every found route sends the next one out.
  const dispatched = useRef(0)

  // Guards against a slow response from an earlier search overwriting a newer
  // one - the classic way a UI ends up showing the wrong answer.
  const requestId = useRef(0)

  const reset = useCallback(() => {
    requestId.current += 1
    setResult(null)
    setCrew(null)
    setError(null)
    setRejected([])
    setLoading(false)
  }, [])

  const findRoute = useCallback(async () => {
    if (!hasLocation) return null

    const id = ++requestId.current
    setLoading(true)
    setError(null)
    setRejected([])

    try {
      const response = await routingApi.findRoute({
        sourceLatitude,
        sourceLongitude,
        priority,
        algorithm,
      })
      if (id !== requestId.current) return null
      setResult(response.data)
      if (response.data?.selectedStation) {
        setCrew({ truck: truckFor(dispatched.current), ...randomCrew() })
        dispatched.current += 1
      } else {
        setCrew(null)
      }
      return response.data
    } catch (err) {
      if (id !== requestId.current) return null
      setResult(null)
      setCrew(null)
      setError({
        code: err.code ?? 'INTERNAL_ERROR',
        message: MESSAGES[err.code] ?? err.message,
      })
      // A failure still carries which stations were ruled out and why.
      setRejected(err.details?.rejected ?? [])
      return null
    } finally {
      if (id === requestId.current) setLoading(false)
    }
  }, [hasLocation, sourceLatitude, sourceLongitude, priority, algorithm])

  // Moving the fire truck invalidates the answer: a route drawn from where it
  // used to be is worse than no route, because it looks correct.
  const previousLocation = useRef(null)
  useEffect(() => {
    const current = hasLocation ? `${sourceLatitude},${sourceLongitude}` : null
    if (previousLocation.current !== null && previousLocation.current !== current) {
      reset()
    }
    previousLocation.current = current
  }, [hasLocation, sourceLatitude, sourceLongitude, reset])

  // Once an answer exists, changing an input re-runs the search rather than
  // leaving figures on screen that no longer describe it.
  const hasResult = result !== null || error !== null
  const inputs = `${priority}|${algorithm}`
  const previousInputs = useRef(inputs)
  useEffect(() => {
    if (previousInputs.current === inputs) return
    previousInputs.current = inputs
    if (hasResult && hasLocation) {
      const timer = setTimeout(findRoute, 300)
      return () => clearTimeout(timer)
    }
  }, [inputs, hasResult, hasLocation, findRoute])

  const status = useMemo(() => {
    if (loading) return STATUS.LOADING
    if (error) return NO_STATION_CODES.has(error.code) ? STATUS.NO_STATION : STATUS.ERROR
    if (result?.selectedStation) return STATUS.SUCCESS
    return hasLocation ? STATUS.READY : STATUS.IDLE
  }, [loading, error, result, hasLocation])

  const value = useMemo(
    () => ({
      priority,
      setPriority,
      algorithm,
      setAlgorithm,
      result,
      crew,
      error,
      rejected,
      loading,
      status,
      findRoute,
      reset,
    }),
    [priority, algorithm, result, crew, error, rejected, loading, status, findRoute, reset],
  )

  return <RouteContext.Provider value={value}>{children}</RouteContext.Provider>
}

/** Reads the shared dispatch state. Throws if used outside the provider. */
export function useRoute() {
  const context = useContext(RouteContext)
  if (context === null) {
    throw new Error('useRoute must be used within a RouteProvider')
  }
  return context
}

export default RouteContext
