import { useCallback, useEffect, useState } from 'react'
import { fireStationApi } from '../api/fireStationApi'

/**
 * Loads every station with its suitability.
 *
 * Suitability is computed server-side, so the page renders what it is given
 * rather than re-deriving the rules in the browser.
 */
export function useFireStations() {
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)

    try {
      const response = await fireStationApi.list()
      setResult(response.data)
    } catch (err) {
      setResult(null)
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  /**
   * Applies an availability change and refreshes, so suitability recomputed by
   * the backend is what the page shows.
   */
  const updateAvailability = useCallback(
    async (id, changes) => {
      await fireStationApi.updateAvailability(id, changes)
      await refresh()
    },
    [refresh],
  )

  return {
    stations: result?.stations ?? [],
    total: result?.total ?? 0,
    suitableCount: result?.suitable_count ?? 0,
    unsuitableCount: result?.unsuitable_count ?? 0,
    loading,
    error,
    refresh,
    updateAvailability,
  }
}

export default useFireStations
