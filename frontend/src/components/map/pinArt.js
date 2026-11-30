/**
 * Emoji pins: an emoji centred in a disc with a coloured ring.
 *
 * A string rather than JSX because Leaflet markers take HTML; the map legend
 * renders the same string, so a pin and its legend entry cannot drift apart.
 */

/** The firefighter shown on the selected destination. */
export const FIREFIGHTER_EMOJI = '\u{1F9D1}\u{1F3FB}\u200D\u{1F692}'

/** The fire engine shown on available and ruled-out destinations. */
export const FIRE_ENGINE_EMOJI = '\u{1F692}'

/**
 * A disc with an emoji in it, drawn in SVG on a 32-unit grid.
 *
 * @param {number} size     rendered width and height in px
 * @param {string} emoji    the character to show
 * @param {object} options
 * @param {string} options.fill   disc colour
 * @param {string} options.ring   ring colour
 * @param {boolean} options.muted grey the emoji out (a ruled-out destination)
 */
export function emojiPinSvg(size, emoji, { fill = '#fff', ring = '#fff', muted = false } = {}) {
  const filter = muted ? 'filter:grayscale(1);opacity:.6;' : ''
  return `
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="${size}" height="${size}"
         style="display:block" aria-hidden="true">
      <circle cx="16" cy="16" r="15" fill="${fill}" stroke="${ring}" stroke-width="2"/>
      <text x="16" y="17" text-anchor="middle" dominant-baseline="central" font-size="19"
            style="${filter}"
            font-family="'Apple Color Emoji','Segoe UI Emoji','Noto Color Emoji',sans-serif">${emoji}</text>
    </svg>`
}

export default emojiPinSvg
