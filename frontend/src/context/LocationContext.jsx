import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import { locationApi } from '../api/locationApi'
import useGeolocation from '../hooks/useGeolocation'
import {
  MAX_LATITUDE, MAX_LONGITUDE, MIN_LATITUDE, MIN_LONGITUDE,
  isValidCoordinate, isValidLatitude, isValidLongitude, parseCoordinatePair,
} from '../utils/coordinates'

/**
 * Holds the emergency's source location for the whole page.
 *
 * A context rather than local state because the point is shared: station
 * ranking and, later, route calculation and the map all read the same
 * coordinates, and none of them should re-derive or re-fetch them.
 *
 * The tracked values are `sourceLatitude`, `sourceLongitude` and
 * `sourceAddress`.
 */
const LocationContext = createContext(null)

const EMPTY = {
  sourceLatitude: null,
  sourceLongitude: null,
  sourceAddress: '',
  source: null,
  accuracy: null,
}

export function LocationProvider({ children }) {
  const [location, setLocation] = useState(EMPTY)
  const [resolving, setResolving] = useState(false)
  const [error, setError] = useState(null)

  const geolocation = useGeolocation()

  const clearLocation = useCallback(() => {
    setLocation(EMPTY)
    setError(null)
    geolocation.clearError()
  }, [geolocation])

  /**
   * Resolves free text into a source location.
   *
   * Text that already looks like a coordinate pair is used directly, skipping
   * the geocoder — a dispatcher who was read coordinates over the radio should
   * not wait on a network round trip, and it keeps the rate-limited provider
   * for input that actually needs it.
   */
  const setFromAddress = useCallback(async (rawInput) => {
    const input = rawInput.trim()
    if (!input) {
      setError('Enter an address or a "latitude, longitude" pair.')
      return false
    }

    const pasted = parseCoordinatePair(input)
    if (pasted) {
      setResolving(true)
      setError(null)
      // Best-effort street name; the coordinates already stand on their own.
      let address = ''
      try {
        const response = await locationApi.reverse(pasted.latitude, pasted.longitude)
        address = response.data.address ?? ''
      } catch {
        address = ''
      }

      setLocation({
        sourceLatitude: pasted.latitude,
        sourceLongitude: pasted.longitude,
        sourceAddress: address,
        source: 'MANUAL',
        accuracy: null,
      })
      setResolving(false)
      return true
    }

    setResolving(true)
    setError(null)
    try {
      const response = await locationApi.geocode(input)
      const { latitude, longitude, address } = response.data

      if (!isValidCoordinate(latitude, longitude)) {
        setError('The geocoder returned an invalid coordinate. Try a more specific address.')
        return false
      }

      setLocation({
        sourceLatitude: latitude,
        sourceLongitude: longitude,
        sourceAddress: address ?? input,
        source: 'GEOCODED',
        accuracy: null,
      })
      return true
    } catch (err) {
      // 404 means the address is wrong; 503 means the provider is down. The
      // backend already phrases both for a human, so pass the message through.
      setError(
        err.status === 404
          ? `No location found for “${input}”. Check the spelling, or add a city.`
          : err.message,
      )
      return false
    } finally {
      setResolving(false)
    }
  }, [])

  /**
   * Accepts a suggestion the dispatcher picked from the dropdown.
   *
   * The provider already resolved it, so this spends no second lookup on text
   * whose coordinates are sitting in hand - which matters when the geocoder
   * allows one request a second.
   */
  const setFromSuggestion = useCallback((suggestion) => {
    if (!suggestion || !isValidCoordinate(suggestion.latitude, suggestion.longitude)) {
      setError('That suggestion has no usable coordinates. Try another.')
      return false
    }

    setError(null)
    setLocation({
      sourceLatitude: suggestion.latitude,
      sourceLongitude: suggestion.longitude,
      sourceAddress: suggestion.address ?? '',
      source: 'GEOCODED',
      accuracy: null,
    })
    return true
  }, [])

  /**
   * Takes latitude and longitude typed straight into the two number fields.
   *
   * The same destination as a pasted pair, reached without the parser: the
   * dispatcher who is reading two numbers off a screen gets a box for each
   * instead of having to assemble them into one string in the right order.
   */
  const setFromCoordinates = useCallback(async (rawLatitude, rawLongitude) => {
    const latitude = Number(String(rawLatitude).trim())
    const longitude = Number(String(rawLongitude).trim())

    if (String(rawLatitude).trim() === '' || String(rawLongitude).trim() === '') {
      setError('Enter both a latitude and a longitude.')
      return false
    }

    if (!isValidLatitude(latitude)) {
      setError(`Latitude must be a number between ${MIN_LATITUDE} and ${MAX_LATITUDE}.`)
      return false
    }

    if (!isValidLongitude(longitude)) {
      setError(`Longitude must be a number between ${MIN_LONGITUDE} and ${MAX_LONGITUDE}.`)
      return false
    }

    setError(null)
    setResolving(true)

    // The coordinates stand on their own; the street name is a nicety, so the
    // point is set first and a failed lookup only leaves the address blank.
    setLocation({
      sourceLatitude: latitude,
      sourceLongitude: longitude,
      sourceAddress: '',
      source: 'MANUAL',
      accuracy: null,
    })

    try {
      const response = await locationApi.reverse(latitude, longitude)
      setLocation((current) => ({
        ...current,
        sourceAddress: response.data.address ?? '',
      }))
    } catch {
      // Keep the coordinates; the address stays blank.
    } finally {
      setResolving(false)
    }

    return true
  }, [])

  /** Asks the browser for a fix, then puts a street name on it. */
  const setFromDevice = useCallback(async () => {
    setError(null)
    const position = await geolocation.requestPosition()
    if (!position) return false

    if (!isValidCoordinate(position.latitude, position.longitude)) {
      setError('Your device reported an invalid position. Enter the address manually.')
      return false
    }

    setLocation({
      sourceLatitude: position.latitude,
      sourceLongitude: position.longitude,
      sourceAddress: '',
      source: 'DEVICE',
      accuracy: position.accuracy,
    })

    // Naming the point is a convenience, so a failure here leaves the usable
    // coordinates in place instead of discarding them.
    setResolving(true)
    try {
      const response = await locationApi.reverse(position.latitude, position.longitude)
      setLocation((current) => ({
        ...current,
        sourceAddress: response.data.address ?? '',
      }))
    } catch {
      // Keep the coordinates; the address stays blank.
    } finally {
      setResolving(false)
    }

    return true
  }, [geolocation])

  const value = useMemo(
    () => ({
      ...location,
      hasLocation: isValidCoordinate(location.sourceLatitude, location.sourceLongitude),
      resolving: resolving || geolocation.loading,
      locating: geolocation.loading,
      error: error ?? geolocation.error,
      permissionDenied: geolocation.permissionDenied,
      geolocationSupported: geolocation.supported,
      setFromAddress,
      setFromSuggestion,
      setFromCoordinates,
      setFromDevice,
      clearLocation,
    }),
    [
      location, resolving, error, geolocation,
      setFromAddress, setFromSuggestion, setFromCoordinates, setFromDevice, clearLocation,
    ],
  )

  return <LocationContext.Provider value={value}>{children}</LocationContext.Provider>
}

/** Reads the shared source location. Throws if used outside the provider. */
export function useLocation() {
  const context = useContext(LocationContext)
  if (context === null) {
    throw new Error('useLocation must be used within a LocationProvider')
  }
  return context
}

export default LocationContext
