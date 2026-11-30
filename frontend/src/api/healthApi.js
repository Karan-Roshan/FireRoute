import apiClient from './apiClient'

/** Service and database status, for the indicator in the status panel. */
export const healthApi = {
  /** GET /health - service, database, profile, version and uptime. */
  check: () => apiClient.get('/health'),

  /** GET /health/ping - liveness only, no database round trip. */
  ping: () => apiClient.get('/health/ping'),
}

export default healthApi
