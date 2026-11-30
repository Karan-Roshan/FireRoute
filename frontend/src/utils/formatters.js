/**
 * Small pure helpers shared across components.
 * Keep anything with a UI dependency out of this file.
 */

/** Formats a distance in metres as "850 m" or "4.2 km". */
export function formatDistance(metres) {
  if (metres == null || Number.isNaN(metres)) return '--'
  return metres < 1000 ? `${Math.round(metres)} m` : `${(metres / 1000).toFixed(1)} km`
}

/** Formats a duration in seconds as "45 s", "7 min" or "1 h 12 min". */
export function formatDuration(seconds) {
  if (seconds == null || Number.isNaN(seconds)) return '--'
  if (seconds < 60) return `${Math.round(seconds)} s`

  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min`

  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}

/**
 * Renders a backend enum as a readable label: `EN_ROUTE` -> "En route".
 *
 * The wire format is SHOUTING_SNAKE_CASE because that is what the API and the
 * database agree on. Printing it unchanged puts raw storage on screen, and a
 * column of capitals reads as shouting rather than as information.
 */
export function formatEnumLabel(value) {
  if (!value) return ''
  const words = String(value).replace(/_/g, ' ').toLowerCase()
  return words.charAt(0).toUpperCase() + words.slice(1)
}
