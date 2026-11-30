/**
 * Page controls for a long list.
 *
 * Numbered rather than "load more", because a dispatcher scanning 274 stations
 * needs to know how far through the list they are and to get back to where they
 * were - both of which an endless scroll takes away.
 */

/** How many numbers sit either side of the current page before a gap is shown. */
const SPAN = 1

/**
 * The numbers to render, with `null` standing for a gap.
 *
 * 274 stations at five a page is fifty-five pages, so every number cannot be
 * drawn. First and last are always present - they are the two a reader jumps to
 * most - with a window around wherever they are now.
 */
export function pageItems(current, total, span = SPAN) {
  // Below this, the windowing costs more width in ellipses than it saves.
  if (total <= 7) {
    return Array.from({ length: total }, (_, index) => index + 1)
  }

  const wanted = new Set([1, total])
  for (let page = current - span; page <= current + span; page += 1) {
    if (page > 1 && page < total) wanted.add(page)
  }

  const items = []
  let previous = 0
  for (const page of [...wanted].sort((a, b) => a - b)) {
    // A gap of exactly one is written out - "… 4 …" is wider than "3 4 5".
    if (page - previous > 1) items.push(null)
    items.push(page)
    previous = page
  }
  return items
}

function Arrow({ direction }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="h-3 w-3"
    >
      <path d={direction === 'previous' ? 'M15 5l-7 7 7 7' : 'M9 5l7 7-7 7'} />
    </svg>
  )
}

function Step({ label, direction, disabled, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-white"
    >
      {direction === 'previous' && <Arrow direction="previous" />}
      {label}
      {direction === 'next' && <Arrow direction="next" />}
    </button>
  )
}

/**
 * @param {{
 *   page: number,
 *   totalPages: number,
 *   onChange: (page: number) => void,
 * }} props
 */
export default function Pagination({ page, totalPages, onChange }) {
  // One page is not a choice, so offering it would be noise.
  if (totalPages <= 1) return null

  return (
    <nav
      aria-label="Fire station list pages"
      className="flex flex-wrap items-center justify-center gap-1"
    >
      <Step
        label="Previous"
        direction="previous"
        disabled={page <= 1}
        onClick={() => onChange(page - 1)}
      />

      {pageItems(page, totalPages).map((item, index) =>
        item === null ? (
          <span
            // Index is the only stable key for a gap: two of them are identical
            // and neither is tied to a page number.
            key={`gap-${index}`}
            aria-hidden="true"
            className="px-1 text-[11px] text-slate-400"
          >
            …
          </span>
        ) : (
          <button
            key={item}
            type="button"
            onClick={() => onChange(item)}
            aria-label={`Page ${item}`}
            aria-current={item === page ? 'page' : undefined}
            className={`h-6 min-w-[1.5rem] rounded-md px-1.5 text-[11px] font-medium transition ${
              item === page
                ? 'bg-slate-900 text-white'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {item}
          </button>
        ),
      )}

      <Step
        label="Next"
        direction="next"
        disabled={page >= totalPages}
        onClick={() => onChange(page + 1)}
      />
    </nav>
  )
}
