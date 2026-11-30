/**
 * Coordinate parsing and validation.
 *
 * Mirrors the bounds the backend enforces, so an impossible coordinate is
 * caught before a request is sent rather than coming back as a 422.
 */

export const MIN_LATITUDE = -90
export const MAX_LATITUDE = 90
export const MIN_LONGITUDE = -180
export const MAX_LONGITUDE = 180

export function isValidLatitude(value) {
  return Number.isFinite(value) && value >= MIN_LATITUDE && value <= MAX_LATITUDE
}

export function isValidLongitude(value) {
  return Number.isFinite(value) && value >= MIN_LONGITUDE && value <= MAX_LONGITUDE
}

export function isValidCoordinate(latitude, longitude) {
  return isValidLatitude(latitude) && isValidLongitude(longitude)
}

/**
 * Reads a "lat, lng" pair out of free text.
 *
 * Lets someone paste coordinates straight into the address box and skip the
 * geocoder entirely — the common case when a dispatcher already has a fix from
 * the caller. Returns null when the text is not a coordinate pair, so the
 * caller falls through to geocoding.
 *
 * @param {string} text
 * @returns {{ latitude: number, longitude: number } | null}
 */
export function parseCoordinatePair(text) {
  if (typeof text !== 'string') return null

  const match = text.trim().match(/^(-?\d+(?:\.\d+)?)\s*[,\s]\s*(-?\d+(?:\.\d+)?)$/)
  if (!match) return null

  const latitude = Number(match[1])
  const longitude = Number(match[2])

  return isValidCoordinate(latitude, longitude) ? { latitude, longitude } : null
}

/** Formats a coordinate pair for display, e.g. `12.9716, 77.5946`. */
export function formatCoordinates(latitude, longitude, precision = 5) {
  if (!isValidCoordinate(latitude, longitude)) return '--'
  return `${latitude.toFixed(precision)}, ${longitude.toFixed(precision)}`
}

const EARTH_RADIUS_KM = 6371.0088

/** Great-circle distance between two points, in kilometres. */
export function haversineKm(lat1, lng1, lat2, lng2) {
  const toRad = (degrees) => (degrees * Math.PI) / 180
  const dLat = toRad(lat2 - lat1)
  const dLng = toRad(lng2 - lng1)
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.sqrt(a))
}
