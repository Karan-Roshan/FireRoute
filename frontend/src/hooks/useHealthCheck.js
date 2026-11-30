import { useCallback, useEffect, useState } from 'react'
import { healthApi } from '../api/healthApi'

/** Slow enough not to add noise, often enough to notice a backend going away. */
const POLL_MS = 30000

/**
 * Service and database status, polled.
 *
 * A failed check is itself the answer - it sets DOWN rather than an error,
 * because "the API is unreachable" is exactly what the indicator exists to say.
 */
export function useHealthCheck() {
  const [health, setHealth] = useState(null)

  const check = useCallback(async () => {
    try {
      const response = await healthApi.check()
      setHealth(response.data)
    } catch {
      setHealth({ status: 'DOWN', database: 'DOWN' })
    }
  }, [])

  useEffect(() => {
    check()
    const timer = setInterval(check, POLL_MS)
    return () => clearInterval(timer)
  }, [check])

  return { health, check }
}

export default useHealthCheck
