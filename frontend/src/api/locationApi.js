import apiClient from './apiClient'

/**
 * Address <-> coordinate conversion, done server-side.
 *
 * The provider is chosen and rate-limited by the backend, so the browser never
 * holds a geocoding key and a burst of typing cannot get the deployment blocked.
 */
export const locationApi = {
  /** GET /location/geocode - an address to a point. */
  geocode: (address) => apiClient.get('/location/geocode', { params: { address } }),

  /** GET /location/reverse - a point to a street address. */
  reverse: (latitude, longitude) =>
    apiClient.get('/location/reverse', { params: { latitude, longitude } }),

  /**
   * GET /location/suggest - autocomplete for a partly typed address.
   *
   * Returns coordinates alongside each suggestion, so picking one costs no
   * second lookup.
   */
  suggest: (query, { limit = 5, signal } = {}) =>
    apiClient.get('/location/suggest', { params: { query, limit }, signal }),
}

export default locationApi
