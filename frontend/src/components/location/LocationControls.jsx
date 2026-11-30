import { useEffect, useRef, useState } from 'react'
import { useLocation } from '../../context/LocationContext'
import useAddressSuggestions from '../../hooks/useAddressSuggestions'
import {
  MAX_LATITUDE, MAX_LONGITUDE, MIN_LATITUDE, MIN_LONGITUDE, formatCoordinates,
} from '../../utils/coordinates'

/** Typing pause before a coordinate edit is applied. */
const COORDINATE_DEBOUNCE_MS = 600

/**
 * Height reserved for the location status box.
 *
 * The "Location set" card is the tallest of the three states and its height is
 * arithmetic rather than a guess: three rows pinned to a 16px line box (48) with
 * two 2px gaps (4), inside 8px of padding top and bottom (16) and a 1px border
 * either side (2). Every row is `truncate`, so no amount of address text can
 * push past it.
 *
 * Fixed rather than a min-height on purpose - the whole point is that priority,
 * algorithm and the route button underneath never move.
 */
const STATUS_SLOT_HEIGHT = 'h-[70px]'

const SOURCE_LABEL = {
  GEOCODED: 'From address',
  DEVICE: 'From device GPS',
  MANUAL: 'Entered coordinates',
}

/**
 * The conventional "locate me" crosshair: a ring, a centre dot and four ticks -
 * the same glyph every map app puts on this control, so it needs no label.
 */
function LocateIcon({ spinning }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={`h-4 w-4 ${spinning ? 'animate-pulse' : ''}`}
    >
      <line x1="12" y1="2" x2="12" y2="5" />
      <line x1="12" y1="19" x2="12" y2="22" />
      <line x1="2" y1="12" x2="5" y2="12" />
      <line x1="19" y1="12" x2="22" y2="12" />
      <circle cx="12" cy="12" r="6" />
      <circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none" />
    </svg>
  )
}

/**
 * Where the emergency is.
 *
 * Address, pasted coordinates and device GPS all converge on the same three
 * values in LocationContext, so whatever reads the location next cannot tell
 * how it was obtained.
 *
 * Renders without a card of its own: it sits inside the control panel.
 */
export default function LocationControls() {
  const [input, setInput] = useState('')
  const {
    sourceLatitude, sourceLongitude, sourceAddress, source, accuracy,
    hasLocation, resolving, locating, error, permissionDenied,
    geolocationSupported, setFromAddress, setFromSuggestion, setFromCoordinates,
    setFromDevice, clearLocation,
  } = useLocation()

  // `open` is the dispatcher's intent, not just "are there results": picking a
  // suggestion or pressing Escape closes the list even though the query - and
  // so the results - are unchanged.
  const [open, setOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState(-1)

  const { suggestions, loading: suggesting } = useAddressSuggestions(input, { enabled: open })
  const showSuggestions = open && (suggestions.length > 0 || suggesting)

  // The two coordinate boxes, held as strings so a half-typed "-" or "12."
  // survives instead of collapsing to NaN.
  const [latInput, setLatInput] = useState('')
  const [lngInput, setLngInput] = useState('')
  const coordinateTimer = useRef(null)

  useEffect(() => () => {
    if (coordinateTimer.current) clearTimeout(coordinateTimer.current)
  }, [])

  // A new set of results invalidates whichever row was highlighted.
  useEffect(() => {
    setActiveIndex(-1)
  }, [suggestions])

  // Whatever fixes the location - GPS, the geocoder, a suggestion - writes its
  // answer into these boxes, so the numbers the device found are the ones the
  // dispatcher then nudges. Clearing empties them, and the address box too.
  useEffect(() => {
    if (sourceLatitude == null || sourceLongitude == null) {
      setLatInput('')
      setLngInput('')
      setInput('')
      setOpen(false)
      return
    }
    setLatInput(String(sourceLatitude))
    setLngInput(String(sourceLongitude))
  }, [sourceLatitude, sourceLongitude])

  const handleChange = (event) => {
    setInput(event.target.value)
    setOpen(true)
  }

  const pick = (suggestion) => {
    setInput(suggestion.name)
    setOpen(false)
    setActiveIndex(-1)
    setFromSuggestion(suggestion)
  }

  const handleKeyDown = (event) => {
    if (event.key === 'Escape') {
      setOpen(false)
      setActiveIndex(-1)
      return
    }

    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      if (suggestions.length === 0) return
      event.preventDefault()
      setOpen(true)
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActiveIndex((current) => {
        const next = current + step
        // Wraps, so holding one arrow key cannot dead-end at either edge.
        if (next < 0) return suggestions.length - 1
        if (next >= suggestions.length) return 0
        return next
      })
      return
    }

    // Enter takes the highlighted suggestion if there is one; otherwise it
    // falls through and submits whatever was typed, as it always did.
    if (event.key === 'Enter' && activeIndex >= 0 && suggestions[activeIndex]) {
      event.preventDefault()
      pick(suggestions[activeIndex])
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setOpen(false)
    await setFromAddress(input)
  }

  /**
   * Applies a coordinate edit as it is typed.
   *
   * Debounced rather than immediate: every keystroke of "28.25" passes through
   * "2", "28", "28.2", each a valid latitude somewhere else entirely, and each
   * would move the map and invalidate the route. Waiting for a pause means only
   * the number the dispatcher meant is ever applied.
   */
  const applyCoordinates = (latitude, longitude) => {
    if (coordinateTimer.current) clearTimeout(coordinateTimer.current)
    if (!latitude.trim() || !longitude.trim()) return

    coordinateTimer.current = setTimeout(() => {
      setOpen(false)
      setFromCoordinates(latitude, longitude)
    }, COORDINATE_DEBOUNCE_MS)
  }

  const handleLatitudeChange = (event) => {
    setLatInput(event.target.value)
    applyCoordinates(event.target.value, lngInput)
  }

  const handleLongitudeChange = (event) => {
    setLngInput(event.target.value)
    applyCoordinates(latInput, event.target.value)
  }

  const handleUseDevice = async () => {
    setOpen(false)
    const ok = await setFromDevice()
    if (ok) setInput('')
  }

  return (
    <div>
      <label htmlFor="source-address" className="field-label">
        Current location
      </label>

      <form onSubmit={handleSubmit} className="space-y-2">
        {/* GPS sits beside the box it replaces: one row, two ways to answer the
            same question. */}
        <div className="flex items-center gap-2">
          <div className="relative min-w-0 flex-1">
            <input
              id="source-address"
              type="text"
              value={input}
              onChange={handleChange}
              onKeyDown={handleKeyDown}
              onFocus={() => setOpen(true)}
              // Closing on blur would fire before a click on a row registers,
              // so the row itself keeps focus on mousedown and this only ever
              // runs for a genuine move away from the control.
              onBlur={() => setOpen(false)}
              placeholder="Address, landmark, or 28.6139, 77.2090"
              autoComplete="off"
              role="combobox"
              aria-expanded={showSuggestions}
              aria-controls="source-address-suggestions"
              aria-autocomplete="list"
              aria-activedescendant={
                activeIndex >= 0 ? `source-address-option-${activeIndex}` : undefined
              }
              className="field-input w-full"
            />

            {showSuggestions && (
              <ul
                id="source-address-suggestions"
                role="listbox"
                aria-label="Address suggestions"
                onMouseDown={(event) => event.preventDefault()}
                className="absolute left-0 right-0 top-full z-[1000] mt-1 max-h-64 animate-pop-in overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg"
              >
                {suggestions.map((suggestion, index) => (
                  <li key={`${suggestion.latitude},${suggestion.longitude},${index}`}>
                    <button
                      type="button"
                      id={`source-address-option-${index}`}
                      role="option"
                      aria-selected={index === activeIndex}
                      onClick={() => pick(suggestion)}
                      onMouseEnter={() => setActiveIndex(index)}
                      className={`block w-full px-3 py-2 text-left transition ${
                        index === activeIndex ? 'bg-info-50' : 'hover:bg-slate-50'
                      }`}
                    >
                      <span className="block truncate text-xs font-medium text-slate-900">
                        {suggestion.name}
                      </span>
                      {suggestion.context && (
                        <span className="mt-0.5 block truncate text-[11px] text-slate-500">
                          {suggestion.context}
                        </span>
                      )}
                    </button>
                  </li>
                ))}

                {suggestions.length === 0 && suggesting && (
                  <li className="px-3 py-2 text-[11px] text-slate-400">Searching…</li>
                )}
              </ul>
            )}
          </div>

          <button
            type="button"
            onClick={handleUseDevice}
            disabled={resolving || !geolocationSupported}
            aria-label="Use my location"
            title={
              geolocationSupported
                ? 'Use my location'
                : 'Location access is unavailable in this browser'
            }
            className="inline-flex h-[38px] w-[38px] shrink-0 items-center justify-center rounded-lg bg-emergency-600 text-white shadow-sm transition hover:bg-emergency-700 active:bg-emergency-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <LocateIcon spinning={locating} />
          </button>
        </div>

        <p className="text-[11px] text-slate-400">
          {resolving && !locating ? 'Locating…' : 'Press Enter to search, or pick a suggestion'}
        </p>
      </form>

      {/* Below the search, because it answers the same question a step lower:
          the exact numbers, once the address box has done what it can. */}
      <div className="mt-3 border-t border-slate-200 pt-3">
        <p className="field-label">Or set coordinates</p>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label htmlFor="source-latitude" className="mb-1 block text-[10px] font-medium text-slate-500">
              Latitude
            </label>
            <input
              id="source-latitude"
              type="number"
              inputMode="decimal"
              step="any"
              min={MIN_LATITUDE}
              max={MAX_LATITUDE}
              value={latInput}
              onChange={handleLatitudeChange}
              placeholder="12.95175"
              autoComplete="off"
              className="field-input font-mono text-xs"
            />
          </div>

          <div>
            <label htmlFor="source-longitude" className="mb-1 block text-[10px] font-medium text-slate-500">
              Longitude
            </label>
            <input
              id="source-longitude"
              type="number"
              inputMode="decimal"
              step="any"
              min={MIN_LONGITUDE}
              max={MAX_LONGITUDE}
              value={lngInput}
              onChange={handleLongitudeChange}
              placeholder="77.49399"
              autoComplete="off"
              className="field-input font-mono text-xs"
            />
          </div>
        </div>

        <p className="mt-1.5 text-[11px] text-slate-400">Applied as you type</p>
      </div>

      {/* One slot, one height, whichever of the three states is showing. The
          panel below - priority, algorithm, the route button - would otherwise
          slide down the moment a location resolved, moving the button out from
          under the cursor that was about to press it. Every line inside is
          single-line and clipped, so the box cannot outgrow the reservation. */}
      <div className={`mt-2 ${STATUS_SLOT_HEIGHT}`}>
        {error ? (
          <div
            role="alert"
            title={error}
            className="flex h-full flex-col justify-center overflow-hidden rounded-lg bg-emergency-50 px-3 py-2"
          >
            <p className="line-clamp-2 text-xs text-emergency-700">{error}</p>
            {permissionDenied && (
              <p className="mt-1 line-clamp-2 text-[11px] text-emergency-600">
                Re-enable location from the padlock icon in the address bar, or type the
                address above.
              </p>
            )}
          </div>
        ) : hasLocation ? (
          <div className="h-full overflow-hidden rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2">
            <div className="flex h-full items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-[10px] leading-4 font-semibold uppercase tracking-wide text-emerald-700">
                  Location set
                  <span className="ml-1.5 font-normal normal-case text-emerald-600">
                    {SOURCE_LABEL[source] ?? ''}
                    {accuracy != null && ` · ±${Math.round(accuracy)} m`}
                  </span>
                </p>
                <p className="mt-0.5 truncate text-xs leading-4 text-slate-800" title={sourceAddress}>
                  {sourceAddress || 'No street address for this point'}
                </p>
                <p className="mt-0.5 truncate font-mono text-[11px] leading-4 text-slate-500">
                  {formatCoordinates(sourceLatitude, sourceLongitude)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  clearLocation()
                  setInput('')
                  setOpen(false)
                }}
                className="shrink-0 rounded border border-emerald-200 bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-600 transition hover:bg-slate-50"
              >
                Clear
              </button>
            </div>
          </div>
        ) : (
          // Holding the space open. Dashed and quiet, so the gap reads as a
          // slot waiting to be filled rather than a rendering fault.
          <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-slate-200 px-3">
            <p className="text-[11px] text-slate-400">No location set yet</p>
          </div>
        )}
      </div>
    </div>
  )
}
