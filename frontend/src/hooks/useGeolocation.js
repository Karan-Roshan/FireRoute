import { useCallback, useState } from 'react'

/** Options tuned for a vehicle: a real fix matters more than a fast one. */
const OPTIONS = {
  enableHighAccuracy: true,
  timeout: 15000,
  // A fix from the last half minute is good enough and avoids waiting on the
  // GPS to re-acquire, which in a built-up area can take much longer.
  maximumAge: 30000,
}

const MESSAGES = {
  1: 'Location permission was denied.',
  2: 'Your device could not determine a position.',
  3: 'Getting a location fix took too long.',
}

/**
 * A one-shot browser location fix.
 *
 * Wraps the callback-based Geolocation API in a promise so a caller can await
 * it, and reports a denied permission separately from a failure - only one of
 * the two can be fixed by the user, and the advice differs.
 */
export function useGeolocation() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [permissionDenied, setPermissionDenied] = useState(false)

  const supported = typeof navigator !== 'undefined' && 'geolocation' in navigator

  const clearError = useCallback(() => {
    setError(null)
    setPermissionDenied(false)
  }, [])

  const requestPosition = useCallback(() => {
    if (!supported) {
      setError('Location is not available in this browser.')
      return Promise.resolve(null)
    }

    setLoading(true)
    setError(null)
    setPermissionDenied(false)

    return new Promise((resolve) => {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          setLoading(false)
          resolve({
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy: position.coords.accuracy,
          })
        },
        (failure) => {
          setLoading(false)
          setPermissionDenied(failure.code === 1)
          setError(MESSAGES[failure.code] ?? 'Could not get your location.')
          resolve(null)
        },
        OPTIONS,
      )
    })
  }, [supported])

  return { requestPosition, clearError, loading, error, permissionDenied, supported }
}

export default useGeolocation
