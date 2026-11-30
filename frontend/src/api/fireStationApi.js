import apiClient from './apiClient'

/**
 * Station endpoints.
 *
 * Every response carries `is_suitable` and `unmet_requirements`, so the page can
 * render suitable and unsuitable stations together with a reason on each
 * rejection.
 */
export const fireStationApi = {
  /**
   * GET /fire-stations
   *
   * @param {{ status?: string, suitableOnly?: boolean }} filters
   */
  list: ({ status, suitableOnly } = {}) =>
    apiClient.get('/fire-stations', {
      params: {
        status: status || undefined,
        suitable_only: suitableOnly || undefined,
      },
    }),

  /**
   * GET /fire-stations/nearby — stations within a radius of a point.
   *
   * Used by the map. The unfiltered list endpoint returns every station in the
   * country, which is right for the availability panel and wrong for a map:
   * fitting the view to all of them zooms out to the whole subcontinent.
   */
  nearby: ({ latitude, longitude, radius = 50, dispatchableOnly, minimumRating, pageSize = 100 }) =>
    apiClient.get('/fire-stations/nearby', {
      params: {
        latitude,
        longitude,
        radius,
        dispatchableOnly: dispatchableOnly || undefined,
        minimumRating: minimumRating ?? undefined,
        pageSize,
      },
    }),

  /**
   * GET /fire-stations/map — markers inside a bounding box.
   *
   * Called as the map is panned and zoomed, so it returns only what a pin and
   * its popup need. A rectangle rather than a radius, because that is the shape
   * a map viewport actually has.
   */
  inViewport: ({ minLatitude, maxLatitude, minLongitude, maxLongitude, limit }) =>
    apiClient.get('/fire-stations/map', {
      params: { minLatitude, maxLatitude, minLongitude, maxLongitude, limit },
    }),

  getById: (id) => apiClient.get(`/fire-stations/${id}`),

  create: (station) => apiClient.post('/fire-stations', station),

  replace: (id, station) => apiClient.put(`/fire-stations/${id}`, station),

  /** PATCH /fire-stations/{id}/availability - send only the fields that changed. */
  updateAvailability: (id, changes) =>
    apiClient.patch(`/fire-stations/${id}/availability`, changes),
}

export default fireStationApi
