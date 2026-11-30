import L from 'leaflet'
import ICONS from '../common/iconPaths'
import { FIRE_ENGINE_EMOJI, FIREFIGHTER_EMOJI, emojiPinSvg } from './pinArt'

/**
 * Leaflet markers, built from the same artwork the React icons use.
 *
 * Leaflet takes an HTML string rather than JSX, which is why `iconPaths` is a
 * plain module: both sides read it, so the fire truck on the map and the one in
 * the header cannot drift apart.
 *
 * The default Leaflet pin is deliberately unused - its images are loaded by a
 * relative URL that breaks under a bundler, and a coloured pin carries meaning
 * here that a generic blue teardrop does not.
 */

/**
 * Red is the fire, the route, and the station the route ends at: the selected
 * destination is a firefighter in a red ring, drawn above every other pin. An
 * available destination is a fire engine in a dark green ring, and one ruled
 * out is a greyed fire engine on grey.
 *
 * Grey rather than hidden, because "we looked and it could not take you" is a
 * different fact from "we did not look", and a dispatcher asked to justify a
 * choice needs to see both.
 */
// Dark green: the ring around an available fire engine.
const STATION_GREEN = '#14532d'
// Red, like the route line that ends at it.
const SELECTED_RED = '#dc2626'
const RULED_OUT_GREY = '#94a3b8'

export const MARKER_COLOURS = {
  fire: '#dc2626',
  selected: SELECTED_RED,
  candidate: STATION_GREEN,
  rejected: RULED_OUT_GREY,
}

function pin(colour, iconName, size = 30) {
  const icon = ICONS[iconName]
  const glyphSize = size * 0.55
  const glyph = icon
    ? `<svg viewBox="${icon.viewBox}" width="${glyphSize}" height="${glyphSize}" fill="#fff"><path d="${icon.path}" fill-rule="${icon.fillRule ?? 'nonzero'}"/></svg>`
    : ''

  return L.divIcon({
    className: '',
    html: `
      <span style="
        display:flex; align-items:center; justify-content:center;
        width:${size}px; height:${size}px;
        background:${colour};
        border:2px solid #fff; border-radius:9999px;
        box-shadow:0 1px 4px rgba(15,23,42,.4);
      ">${glyph}</span>
    `,
    iconSize: [size, size],
    // Centred, so the pin sits on its coordinate rather than beside it.
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2],
  })
}

/** Wraps ringed-disc artwork as a centred Leaflet marker with a soft shadow. */
function discPin(svg, size) {
  return L.divIcon({
    className: '',
    html: `<span style="display:block;border-radius:9999px;box-shadow:0 1px 4px rgba(15,23,42,.4);">${svg}</span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2],
  })
}

// The fire itself: where the emergency is, and where the route starts.
export const fireIcon = pin(MARKER_COLOURS.fire, 'fire', 34)

// The chosen destination shows the firefighter dispatched from it; every other
// destination in view is a fire engine in a dark green ring when available, and a
// greyed fire engine on grey when ruled out.
export const selectedStationIcon = discPin(
  emojiPinSvg(36, FIREFIGHTER_EMOJI, { ring: MARKER_COLOURS.selected }), 36,
)
export const candidateStationIcon = discPin(
  emojiPinSvg(30, FIRE_ENGINE_EMOJI, { ring: MARKER_COLOURS.candidate }), 30,
)
export const rejectedStationIcon = discPin(
  emojiPinSvg(26, FIRE_ENGINE_EMOJI, { fill: MARKER_COLOURS.rejected, muted: true }), 26,
)

export default {
  fireIcon,
  selectedStationIcon,
  candidateStationIcon,
  rejectedStationIcon,
}
