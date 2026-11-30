import ICONS from './iconPaths'

/**
 * Vector icons, drawn inline.
 *
 * Paths come from `iconPaths`, which the Leaflet markers share — so the same
 * artwork is used wherever an icon appears.
 */


/**
 * Render one icon.
 *
 * Decorative by default — the surrounding text already says what it means, and
 * a screen reader announcing "fire truck" before the page title is noise.
 * Pass a `title` when the icon carries meaning on its own.
 */
export default function Icon({ name, className = 'h-5 w-5', title, style }) {
  const icon = ICONS[name]
  if (!icon) return null

  return (
    <svg
      viewBox={icon.viewBox}
      className={className}
      style={style}
      fill="currentColor"
      role={title ? 'img' : undefined}
      aria-hidden={title ? undefined : true}
      focusable="false"
    >
      {title && <title>{title}</title>}
      <path d={icon.path} fillRule={icon.fillRule} />
    </svg>
  )
}
