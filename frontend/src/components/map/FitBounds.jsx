import { useEffect } from 'react'
import { useMap } from 'react-leaflet'

/**
 * Keeps everything in view as the answer changes.
 *
 * Re-fits whenever the route or the marker set changes, which is what makes the
 * map "update when the user searches again" rather than leaving the viewport on
 * the previous emergency.
 */
export default function FitBounds({ bounds, fallbackCenter, fallbackZoom = 13, maxSpanDegrees }) {
  const map = useMap()

  // A primitive key, so the effect re-runs on a genuinely different extent
  // rather than on every new array identity.
  const signature = bounds?.length ? JSON.stringify(bounds) : null

  useEffect(() => {
    if (!map) return

    if (bounds?.length >= 2) {
      const latitudes = bounds.map((point) => point[0])
      const longitudes = bounds.map((point) => point[1])
      const span = Math.max(
        Math.max(...latitudes) - Math.min(...latitudes),
        Math.max(...longitudes) - Math.min(...longitudes),
      )

      // A stray far-away marker would otherwise drag the view out to national
      // scale and shrink everything that matters to a dot. Centre instead.
      if (maxSpanDegrees && span > maxSpanDegrees) {
        map.setView(bounds[0], fallbackZoom)
      } else {
        map.fitBounds(bounds, { padding: [40, 40], maxZoom: 16 })
      }
    } else if (bounds?.length === 1) {
      map.setView(bounds[0], 15)
    } else if (fallbackCenter) {
      map.setView(fallbackCenter, fallbackZoom)
    }
    // `signature` stands in for `bounds`; see above.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, signature, fallbackCenter?.[0], fallbackCenter?.[1], fallbackZoom, maxSpanDegrees])

  return null
}
