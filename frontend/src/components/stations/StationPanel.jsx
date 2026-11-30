import { useEffect, useMemo, useRef, useState } from 'react'
import StationCard from './StationCard'
import Pagination from '../common/Pagination'
import StationFilters, {
  EMPTY_FILTERS,
  StationSearch,
  activeFilterCount,
  filterStations,
} from './StationFilters'
import useFireStations from '../../hooks/useFireStations'

/** Cards per page: two full rows of three on a desktop, three rows of two below that. */
const PAGE_SIZE = 6

function CountPill({ label, value, tone }) {
  return (
    <span className={`rounded-md px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${tone}`}>
      {value} {label}
    </span>
  )
}

/**
 * The station section of the single page.
 *
 * Suitable and unsuitable stations are shown in one list, suitable first, so
 * the whole picture is visible without navigating anywhere.
 */
export default function StationPanel() {
  const { stations, total, suitableCount, unsuitableCount, loading, error, refresh, updateAvailability } =
    useFireStations()

  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const narrowed = activeFilterCount(filters) > 0

  const panel = useRef(null)

  /**
   * Turns the page and brings its top back into view.
   *
   * The controls are at the top of the panel and the pager is at the bottom, so
   * pressing Next from where the pager is leaves the reader looking at the end
   * of the new page rather than its start. Scrolling back is what makes the
   * numbers mean anything - and `scroll-behavior: smooth` carries the eye with
   * it instead of teleporting.
   */
  const goToPage = (next) => {
    setPage(next)
    panel.current?.scrollIntoView({ block: 'start' })
  }

  // Suitable first; the backend already returns them in name order.
  const ordered = useMemo(
    () =>
      filterStations(stations, filters).sort(
        (a, b) => Number(b.is_suitable) - Number(a.is_suitable),
      ),
    [stations, filters],
  )

  const totalPages = Math.max(1, Math.ceil(ordered.length / PAGE_SIZE))

  // Clamped rather than trusted: closing a station can shorten the list under
  // a page that is already open, and page 40 of 12 would render as empty.
  const currentPage = Math.min(page, totalPages)
  const firstIndex = (currentPage - 1) * PAGE_SIZE
  const visible = ordered.slice(firstIndex, firstIndex + PAGE_SIZE)

  // A new filter is a different question, so page 3 of the previous answer is
  // not a meaningful place to land.
  const filterSignature = JSON.stringify(filters)
  useEffect(() => {
    setPage(1)
  }, [filterSignature])

  return (
    <section ref={panel} className="card scroll-mt-20">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
        <div>
          <h2 className="card-title">Fire Station Availability</h2>
          <p className="card-subtitle">
            Real-time fire trucks and availability.
          </p>
        </div>

        {/* Find it, narrow it, reload it - in that order, left to right. */}
        <div className="flex min-w-0 flex-1 items-center justify-end gap-2">
          <StationSearch
            value={filters.query}
            onChange={(query) => setFilters((current) => ({ ...current, query }))}
            resultCount={ordered.length}
          />
          <StationFilters filters={filters} onChange={setFilters} />
          <button
            type="button"
            onClick={refresh}
            disabled={loading}
            className="shrink-0 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? 'Loading...' : 'Refresh'}
          </button>
        </div>
      </div>

      {!error && total > 0 && (
        <div className="px-4 pt-3 sm:px-5">
          <div className="flex flex-wrap items-center gap-1.5">
            {/* The pills describe the whole dataset, so they stay put while the
                list narrows - and the count beside them says how much of it is
                on screen, which is the question a filtered list raises. */}
            <CountPill
              label="Suitable"
              value={suitableCount}
              tone="bg-emerald-50 text-emerald-700 ring-emerald-200"
            />
            <CountPill
              label="Not suitable"
              value={unsuitableCount}
              tone="bg-emergency-50 text-emergency-700 ring-emergency-200"
            />
            <CountPill
              label="Total"
              value={total}
              tone="bg-slate-50 text-slate-600 ring-slate-200"
            />

            {ordered.length > 0 && (
              <span className="ml-1 text-[11px] font-medium text-slate-500">
                Showing {firstIndex + 1}–{firstIndex + visible.length} of {ordered.length}
                {narrowed && ' matching'}
              </span>
            )}
          </div>
        </div>
      )}

      {error && (
        <div className="m-4 rounded-lg sm:m-5 bg-emergency-50 px-3 py-2.5 text-sm text-emergency-700">
          {error}
          <p className="mt-1 text-xs text-emergency-600">
            Make sure the backend is running on port 8080.
          </p>
        </div>
      )}

      {!error && loading && stations.length === 0 && (
        <p className="px-4 py-6 sm:px-5 text-sm text-slate-500">Loading fire stations...</p>
      )}

      {!error && !loading && stations.length === 0 && (
        <p className="px-4 py-6 sm:px-5 text-sm text-slate-500">No fire stations registered yet.</p>
      )}

      {!error && !loading && stations.length > 0 && ordered.length === 0 && (
        <div className="px-4 py-6 sm:px-5">
          <p className="text-sm text-slate-500">
            No fire station matches these filters.
          </p>
          <button
            type="button"
            onClick={() => setFilters(EMPTY_FILTERS)}
            className="mt-1.5 text-xs font-medium text-info-700 underline underline-offset-2 hover:text-info-800"
          >
            Clear all filters
          </button>
        </div>
      )}

      {ordered.length > 0 && (
        <>
          <div className="grid auto-rows-fr gap-3 p-4 sm:p-5 md:grid-cols-2 xl:grid-cols-3">
            {visible.map((station, index) => (
              <div
                // Keyed on the page as well as the station, so turning the page
                // remounts the cards and the entrance plays again - otherwise
                // page two would appear fully formed while page one animated.
                key={`${currentPage}:${station.id}`}
                className="animate-rise-in"
                // A short stagger reads as a list arriving in order. Longer than
                // about 40ms a card and it starts to feel like waiting.
                style={{ animationDelay: `${index * 35}ms` }}
              >
                <StationCard
                  station={station}
                  onUpdateAvailability={updateAvailability}
                />
              </div>
            ))}
          </div>

          <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
            <Pagination page={currentPage} totalPages={totalPages} onChange={goToPage} />
          </div>
        </>
      )}
    </section>
  )
}
