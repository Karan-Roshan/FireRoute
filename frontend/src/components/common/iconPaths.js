/**
 * Icon path data.
 *
 * Kept separate from the React component because Leaflet markers are built from
 * an HTML string, not from JSX. Both read this, so the fire truck in the header
 * and the fire truck on the map cannot drift apart.
 *
 * The paths are embedded rather than delivered through an icon-font runtime,
 * which costs about 102 KB to render artwork whose path data is a few hundred
 * bytes each.
 *
 * `truck` is adapted from Font Awesome Free's truck-medical, CC BY 4.0 —
 * https://fontawesome.com/license/free. The rest are drawn for this project on
 * a 24x24 grid, so they share a stroke weight and optical size with each other.
 */

export const ICONS = {
  /** A flame with an inner tongue: the map pin for the fire's location. */
  fire: {
    viewBox: '0 0 24 24',
    fillRule: 'evenodd',
    path:
      'M12.5 2c.7 3.2-.9 5-2.5 6.7C8.4 10.4 6 12.5 6 15.9 6 19.3 8.7 22 12 22s6-2.7 6-6.1c0-2.9-1.4-5-2.7-6.4-.2 1.6-1 2.8-2.1 3.4.6-3.9-.3-8.1-.7-10.9zM12 20.2c-1.5 0-2.7-1.2-2.7-2.7 0-1.7 1.3-2.7 2.3-3.8.3 1 1 1.8 1.8 2.1.1-.6.4-1.2.9-1.6.4.8.7 1.8.7 2.9 0 1.7-1.3 3.1-3 3.1z',
  },

  /**
   * A plain truck: the app's logo in the header. Font Awesome's truck-medical
   * with the medical cross removed, so it reads as a fire truck, not an
   * fire truck.
   */
  truck: {
    viewBox: '0 0 576 512',
    path:
      'M64 32C28.7 32 0 60.7 0 96L0 384c0 35.3 28.7 64 64 64l3.3 0c10.4 36.9 44.4 64 84.7 64s74.2-27.1 84.7-64l102.6 0c10.4 36.9 44.4 64 84.7 64s74.2-27.1 84.7-64l3.3 0c35.3 0 64-28.7 64-64l0-146.7c0-17-6.7-33.3-18.7-45.3L512 146.7c-12-12-28.3-18.7-45.3-18.7l-50.7 0 0-32c0-35.3-28.7-64-64-64L64 32zM512 237.3l0 50.7-96 0 0-96 50.7 0 45.3 45.3zM152 384a40 40 0 1 1 0 80 40 40 0 1 1 0-80zm232 40a40 40 0 1 1 80 0 40 40 0 1 1 -80 0z',
  },

  /**
   * The bare medical cross. Used for the station map pins: at 12px across, the
   * building-with-a-cross glyph collapses into an unreadable smudge, while a
   * plain cross stays a cross at any size.
   */
  plus: {
    viewBox: '0 0 24 24',
    path: 'M10 3h4v7h7v4h-7v7h-4v-7H3v-4h7z',
  },

  /** A building with a cross: the map pin for a station. */
  station: {
    viewBox: '0 0 24 24',
    path:
      'M4 21V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v15h-6v-4a2 2 0 0 0-4 0v4H4zm7.1-13.2v2.1H9v1.8h2.1v2.1h1.8v-2.1H15v-1.8h-2.1V7.8h-1.8z',
  },

  /** The locate crosshair: a ring, a centre dot and four ticks. */
  locationCrosshairs: {
    viewBox: '0 0 24 24',
    path:
      'M11 2h2v3.06A7 7 0 0 1 18.94 11H22v2h-3.06A7 7 0 0 1 13 18.94V22h-2v-3.06A7 7 0 0 1 5.06 13H2v-2h3.06A7 7 0 0 1 11 5.06V2zm1 5a5 5 0 1 0 0 10 5 5 0 0 0 0-10zm0 3.2a1.8 1.8 0 1 1 0 3.6 1.8 1.8 0 0 1 0-3.6z',
  },

  /** A path between two points, for anything about the drawn route. */
  route: {
    viewBox: '0 0 24 24',
    path:
      'M6 2a3 3 0 0 0-3 3c0 2.1 3 5.5 3 5.5S9 7.1 9 5a3 3 0 0 0-3-3zm0 2.1a1 1 0 1 1 0 2 1 1 0 0 1 0-2zM18 13a3 3 0 0 0-3 3c0 2.1 3 5.5 3 5.5s3-3.4 3-5.5a3 3 0 0 0-3-3zm0 2.1a1 1 0 1 1 0 2 1 1 0 0 1 0-2zM6 12.5v2.2a2.3 2.3 0 0 0 2.3 2.3h5.2v-1.8H8.3a.5.5 0 0 1-.5-.5v-2.2H6z',
  },

  /** A warning triangle, for a rejection or a failed lookup. */
  triangleExclamation: {
    viewBox: '0 0 24 24',
    path:
      'M12 2.6c.63 0 1.21.33 1.53.87l9 15.3A1.78 1.78 0 0 1 21 21.4H3a1.78 1.78 0 0 1-1.53-2.63l9-15.3c.32-.54.9-.87 1.53-.87zm-.9 6v5.4h1.8V8.6h-1.8zm0 6.8v1.8h1.8v-1.8h-1.8z',
  },
}

export default ICONS
