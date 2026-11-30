import { useEffect, useRef, useState } from 'react'

/**
 * Search and filters for the station list.
 *
 * Applied in the browser rather than by re-querying: the panel already holds
 * every station, so narrowing them is a pure function of state the page has.
 * That makes search-as-you-type instant, and means a filter cannot disagree
 * with the counts beside it.
 *
 * Suitability is not re-derived here - the backend computes it and the filter
 * only reads `is_suitable`, so the rules that decide it live in one place.
 */

/** Every filter off. Also the shape the panel initialises its state to. */
export const EMPTY_FILTERS = {
  query: '',
  suitability: 'ALL',
  status: 'ALL',
  facilities: [],
}

const SUITABILITY_OPTIONS = [
  { value: 'ALL', label: 'Any suitability' },
  { value: 'SUITABLE', label: 'Suitable only' },
  { value: 'UNSUITABLE', label: 'Not suitable only' },
]

const STATUS_OPTIONS = [
  { value: 'ALL', label: 'Any status' },
  { value: 'ACTIVE', label: 'Active' },
  { value: 'FULL', label: 'All trucks out' },
  { value: 'INACTIVE', label: 'Inactive' },
]

/**
 * The toggles, each a predicate.
 *
 * Written as tests rather than field names so "has a free available truck" can
 * sit beside the three equipment flags without being a special case.
 */
const FACILITIES = [
  { key: 'AVAILABLE_TRUCKS', label: 'Free fire truck', test: (station) => station.available_trucks > 0 },
]

const FACILITY_TEST = Object.fromEntries(FACILITIES.map((f) => [f.key, f.test]))

/**
 * Narrows the list.
 *
 * Filters combine with AND - each one the dispatcher adds asks a further
 * question of the same station, which is what "and it must also have a free
 * available truck" means when read aloud.
 *
 * The text is matched as separate words in any order, so "lucknow station"
 * finds "A M S Fire Station, Lucknow". Requiring the typed order would fail on the
 * common case of remembering the place before the name.
 */
export function filterStations(stations, filters) {
  const tokens = filters.query.trim().toLowerCase().split(/\s+/).filter(Boolean)

  return stations.filter((station) => {
    if (filters.suitability === 'SUITABLE' && !station.is_suitable) return false
    if (filters.suitability === 'UNSUITABLE' && station.is_suitable) return false
    if (filters.status !== 'ALL' && station.status !== filters.status) return false

    if (!filters.facilities.every((key) => FACILITY_TEST[key]?.(station))) return false

    if (tokens.length === 0) return true

    // Address is optional in the dataset, hence the fallback: a station with
    // no street address must still be findable by name.
    const haystack = `${station.name} ${station.address ?? ''}`.toLowerCase()
    return tokens.every((token) => haystack.includes(token))
  })
}

/** How many filters are narrowing the list, for the "Clear" affordance. */
export function activeFilterCount(filters) {
  return (
    (filters.query.trim() ? 1 : 0) +
    (filters.suitability === 'ALL' ? 0 : 1) +
    (filters.status === 'ALL' ? 0 : 1) +
    filters.facilities.length
  )
}

/** The conventional magnifier, drawn inline like the locate crosshair. */
function SearchIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      aria-hidden="true"
      className="h-3.5 w-3.5"
    >
      <circle cx="11" cy="11" r="7" />
      <line x1="16.2" y1="16.2" x2="21" y2="21" />
    </svg>
  )
}

/**
 * The search box.
 *
 * Separate from the filter row because it belongs beside Refresh in the panel
 * header, where the eye looks first when a list is too long to read.
 */
export function StationSearch({ value, onChange, resultCount }) {
  return (
    <div className="relative min-w-0 flex-1 sm:w-64 sm:flex-none">
      <span className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400">
        <SearchIcon />
      </span>

      <input
        type="text"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Search name or address"
        aria-label="Search fire stations by name or address"
        autoComplete="off"
        className="field-input !min-h-0 w-full py-1.5 pl-8 pr-7 text-xs"
      />

      {value && (
        <button
          type="button"
          onClick={() => onChange('')}
          aria-label="Clear search"
          title={`Clear search (${resultCount} shown)`}
          className="absolute right-1.5 top-1/2 flex h-5 w-5 -translate-y-1/2 items-center justify-center rounded text-sm text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
        >
          ×
        </button>
      )}
    </div>
  )
}

function Toggle({ label, pressed, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={pressed}
      className={`rounded-md px-2 py-1 text-[11px] font-medium ring-1 ring-inset transition ${
        pressed
          ? 'bg-info-600 text-white ring-info-600'
          : 'bg-white text-slate-600 ring-slate-200 hover:bg-slate-50'
      }`}
    >
      {label}
    </button>
  )
}

function Select({ label, value, options, onChange }) {
  return (
    <select
      value={value}
      onChange={(event) => onChange(event.target.value)}
      aria-label={label}
      className="!min-h-0 w-full rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 shadow-sm transition focus:border-info-500 focus:outline-none focus:ring-1 focus:ring-info-500"
    >
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  )
}

/** A funnel, the conventional glyph for "narrow this list". */
function FilterIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="h-3.5 w-3.5"
    >
      <path d="M3 5h18l-7 8v6l-4 2v-8z" />
    </svg>
  )
}

/**
 * The filters, behind one button.
 *
 * Six controls laid out in the header crowded the title and pushed the list
 * down the page; folded into a popover they cost one button until they are
 * wanted. The count on the trigger is what keeps that honest - a filter hidden
 * inside a closed panel would otherwise silently shorten the list.
 *
 * @param {{
 *   filters: typeof EMPTY_FILTERS,
 *   onChange: (filters: typeof EMPTY_FILTERS) => void,
 * }} props
 */
export default function StationFilters({ filters, onChange }) {
  const [open, setOpen] = useState(false)
  const container = useRef(null)
  const active = activeFilterCount(filters)

  // A popover that ignores Escape and outside clicks is a trap on a page this
  // dense, where the next thing clicked is usually somewhere else entirely.
  useEffect(() => {
    if (!open) return undefined

    const onPointerDown = (event) => {
      if (!container.current?.contains(event.target)) setOpen(false)
    }
    const onKeyDown = (event) => {
      if (event.key === 'Escape') setOpen(false)
    }

    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  const toggleFacility = (key) => {
    const next = filters.facilities.includes(key)
      ? filters.facilities.filter((item) => item !== key)
      : [...filters.facilities, key]
    onChange({ ...filters, facilities: next })
  }

  return (
    <div ref={container} className="relative shrink-0">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-controls="station-filter-panel"
        className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium shadow-sm transition ${
          active > 0
            ? 'border-info-300 bg-info-50 text-info-800 hover:bg-info-100'
            : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
        }`}
      >
        <FilterIcon />
        Filter
        {active > 0 && (
          <span className="ml-0.5 inline-flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-info-600 px-1 text-[10px] font-semibold text-white">
            {active}
          </span>
        )}
      </button>

      {open && (
        <div
          id="station-filter-panel"
          role="dialog"
          aria-label="Filter fire stations"
          // Above the map, which Leaflet stacks at its own z-index.
          className="absolute right-0 top-full z-[1000] mt-1.5 w-60 animate-pop-in rounded-lg border border-slate-200 bg-white p-3 shadow-lg"
        >
          <div className="space-y-2.5">
            <div>
              <p className="mb-1 text-[10px] font-semibold tracking-wide text-slate-500">
                Suitability
              </p>
              <Select
                label="Filter by suitability"
                value={filters.suitability}
                options={SUITABILITY_OPTIONS}
                onChange={(value) => onChange({ ...filters, suitability: value })}
              />
            </div>

            <div>
              <p className="mb-1 text-[10px] font-semibold tracking-wide text-slate-500">
                Status
              </p>
              <Select
                label="Filter by status"
                value={filters.status}
                options={STATUS_OPTIONS}
                onChange={(value) => onChange({ ...filters, status: value })}
              />
            </div>

            <div>
              <p className="mb-1 text-[10px] font-semibold tracking-wide text-slate-500">
                Must have
              </p>
              <div className="flex flex-wrap gap-1.5">
                {FACILITIES.map((facility) => (
                  <Toggle
                    key={facility.key}
                    label={facility.label}
                    pressed={filters.facilities.includes(facility.key)}
                    onClick={() => toggleFacility(facility.key)}
                  />
                ))}
              </div>
            </div>
          </div>

          <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5">
            <button
              type="button"
              onClick={() => onChange(EMPTY_FILTERS)}
              disabled={active === 0}
              className="text-[11px] font-medium text-slate-500 underline underline-offset-2 transition hover:text-slate-800 disabled:cursor-not-allowed disabled:no-underline disabled:opacity-40"
            >
              Clear all
            </button>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="rounded-md bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-slate-800"
            >
              Done
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
