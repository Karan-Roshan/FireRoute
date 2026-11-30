import apiClient from './apiClient'

/**
 * The main route API.
 *
 * One call runs the whole pipeline server-side — find nearby stations, filter
 * on availability, route over the road network, rank, select —
 * so the page never re-implements the rules that decide where a fire truck goes.
 *
 * This endpoint speaks camelCase, unlike the station endpoints.
 */
export const routingApi = {
  /**
   * POST /route/find
   *
   * @param {{
   *   sourceLatitude: number, sourceLongitude: number,
   *   priority?: string, algorithm?: string,
   *   optimiseFor?: string, radiusKm?: number
   * }} params
   */
  findRoute: ({
    sourceLatitude,
    sourceLongitude,
    priority,
    algorithm = 'AUTOMATIC',
    optimiseFor = 'travel_time',
    radiusKm = 25,
  }) =>
    apiClient.post('/route/find', {
      sourceLatitude,
      sourceLongitude,
      priority: priority || null,
      algorithm,
      optimiseFor,
      radiusKm,
    }),
}

export default routingApi
