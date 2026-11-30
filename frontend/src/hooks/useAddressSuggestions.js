import { useEffect, useState } from 'react'
import { locationApi } from '../api/locationApi'

/** Below this, a query matches too much to be worth a request. */
const MIN_LENGTH = 3

/** Typing pause before asking. The provider allows one request a second. */
const DEBOUNCE_MS = 350

/**
 * Address suggestions for a partly typed query.
 *
 * Debounced and abortable: a dispatcher types faster than the geocoder answers,
 * and without cancellation an early reply can land after a later one and
 * repopulate the list with results for a query that is no longer on screen.
 *
 * @param {string} query
 * @param {{ enabled?: boolean }} options
 */
export function useAddressSuggestions(query, { enabled = true } = {}) {
  const [suggestions, setSuggestions] = useState([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const text = query.trim()

    if (!enabled || text.length < MIN_LENGTH) {
      setSuggestions([])
      setLoading(false)
      return undefined
    }

    const controller = new AbortController()
    setLoading(true)

    const timer = setTimeout(async () => {
      try {
        const response = await locationApi.suggest(text, { signal: controller.signal })
        setSuggestions(response.data ?? [])
      } catch {
        // An aborted request is the normal case here, and a failed lookup is
        // not worth an error message: the address box still accepts free text.
        setSuggestions([])
      } finally {
        setLoading(false)
      }
    }, DEBOUNCE_MS)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query, enabled])

  return { suggestions, loading }
}

export default useAddressSuggestions
