import { useCallback, useMemo, useState } from 'react'
import { MapContainer, Marker, Polyline, Popup, TileLayer, ZoomControl } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import Icon from '../common/Icon'
import FitBounds from './FitBounds'
import ViewportStations from './ViewportStations'
import {
  fireIcon,
  candidateStationIcon,
  rejectedStationIcon,
  selectedStationIcon,
} from './markers'
import { MARKER_COLOURS } from './markers'
import { FIRE_ENGINE_EMOJI, FIREFIGHTER_EMOJI, emojiPinSvg } from './pinArt'
import { useLocation } from '../../context/LocationContext'
import { useRoute } from '../../context/RouteContext'
import { TRIP, useTracking } from '../../context/TrackingContext'
import { formatEnumLabel } from '../../utils/formatters'

/**
 * A legend swatch drawn the same way the map's station pins are.
 *
 * Both the colour and the size are read from the pins rather than restated, so
 * a legend cannot end up describing a map that no longer looks like it: the
 * chosen station is the biggest and the only blue one, the rest are green
 * crosses that differ only in size.
 */
function LegendMark({ label, colour, icon, size = 16 }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="inline-flex shrink-0 items-center justify-center rounded-full"
        style={{ background: colour, width: size, height: size }}
        aria-hidden="true"
      >
        <Icon name={icon} className="text-white" style={{ width: size * 0.6, height: size * 0.6 }} />
      </span>
      <span className="text-[11px] text-slate-600">{label}</span>
    </span>
  )
}

/** A legend swatch drawn with the same emoji artwork as the matching pin. */
function EmojiMark({ label, svg }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      {/* Static artwork from our own module, not user input. */}
      <span className="inline-flex shrink-0" dangerouslySetInnerHTML={{ __html: svg }} />
      <span className="text-[11px] text-slate-600">{label}</span>
    </span>
  )
}

/** One row of a marker popup. */
function PopupHeading({ heading, tone }) {
  return (
    <p className={`text-[11px] font-semibold uppercase tracking-wide ${tone}`}>{heading}</p>
  )
}

// Delhi, so the map opens somewhere useful before a location has been set.
const DEFAULT_CENTER = [28.6139, 77.2090]

// The widest the map will ever zoom out on its own. Without a ceiling, a
// far-flung station drags the fit out to national scale and everything that
// matters shrinks to a dot.
const MAX_FIT_SPAN_DEGREES = 2.0

/** The station shape differs between endpoints; this is the common subset. */
function normalise(station) {
  if (!station) return null
  return {
    id: station.id,
    name: station.name,
    address: station.address ?? '',
    latitude: station.latitude,
    longitude: station.longitude,
    availableTrucks: station.availableTrucks ?? station.available_trucks ?? 0,
    totalTrucks: station.totalTrucks ?? station.total_trucks ?? 0,
    status: station.status,
  }
}

/**
 * The map: where the fire is, which station's truck is going, and the way there.
 *
 * Drawn from the same context the panels read, so the line on the map and the
 * figures beside it always describe one dispatch.
 */
export default function RouteMap() {
  const { sourceLatitude, sourceLongitude, sourceAddress, hasLocation } = useLocation()
  const { result } = useRoute()
  const { trip, tracking, truckPosition, driven, remaining, remainingKm, remainingMinutes } =
    useTracking()

  const [inView, setInView] = useState({ total: 0, returned: 0, truncated: false })
  const handleCountChange = useCallback((counts) => setInView(counts), [])

  // The fire stays where the dispatcher put it; it is the truck that moves.
  const incident = useMemo(
    () => (hasLocation ? [sourceLatitude, sourceLongitude] : null),
    [hasLocation, sourceLatitude, sourceLongitude],
  )

  const selected = useMemo(() => normalise(result?.selectedStation), [result])

  const alternatives = useMemo(
    () => (result?.alternativeStations ?? []).map((item) => normalise(item.station)),
    [result],
  )

  const rejected = useMemo(
    () => (result?.rejectedStations ?? []).map((item) => normalise(item.station)).filter(Boolean),
    [result],
  )

  // Memoised so the fallback empty array is not a fresh identity each render,
  // which would re-fit the map's bounds continuously while no route exists.
  const routeLine = useMemo(() => result?.routeCoordinates ?? [], [result])

  // Everything that must stay on screen: the fire, the station and the drawn
  // route. Built from the station's fixed position rather than the moving
  // truck, so the map does not re-fit on every step of the drive.
  const bounds = useMemo(() => {
    const points = []
    if (incident) points.push(incident)
    if (selected) points.push([selected.latitude, selected.longitude])
    routeLine.forEach((point) => points.push(point))
    return points
  }, [incident, selected, routeLine])

  return (
    <section className="card overflow-hidden">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-slate-100 px-4 py-3 sm:px-5">
        {/* The destination in the heading, so the map says what it is showing
            without the reader having to trace the line to its end. */}
        <h2 className="card-title">
          {selected ? `Route from ${selected.name} to Fire Location` : 'Map'}
        </h2>
      </div>

      {/* On a desktop the map takes whatever the viewport leaves after the
          header, the page title and this card's own heading and legend, so the
          whole card - legend included - is visible on load without scrolling.
          Clamped so a short window still gets a usable map and a tall one does
          not get an oversized one. */}
      <div className="h-[300px] w-full sm:h-[420px] lg:h-[calc(100dvh-310px)] lg:max-h-[680px] lg:min-h-[340px]">
        {/* Leaflet's defaults move a whole zoom level at a time, and a level is
            a doubling - one notch of the wheel jumps from a street to a
            district. These four options break that into finer steps:

            `zoomSnap` is the granularity the map may settle at, and it governs
            the rest: leave it at 1 and a half-level step is rounded straight
            back up to a whole one. `zoomDelta` is what the +/- buttons, the
            keyboard and a double-click move. `wheelPxPerZoomLevel` is how far
            the wheel must travel to cover one level, so raising it is what
            makes a trackpad gesture glide instead of snapping, and the shorter
            debounce starts that motion sooner.

            The trade is that tiles are drawn for whole levels, so between them
            they are scaled and look a touch softer - the usual cost of
            continuous zoom, and why the step is a quarter rather than nothing. */}
        <MapContainer
          center={DEFAULT_CENTER}
          zoom={12}
          zoomSnap={0.25}
          zoomDelta={0.5}
          wheelPxPerZoomLevel={240}
          wheelDebounceTime={20}
          scrollWheelZoom
          zoomControl={false}
          className="h-full w-full"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            maxZoom={19}
          />
          <ZoomControl position="topright" />
          <ViewportStations
            excludeIds={[
              ...(selected ? [selected.id] : []),
              ...alternatives.map((station) => station.id),
              ...rejected.map((station) => station.id),
            ]}
            onCountChange={handleCountChange}
          />

          {/* While the truck drives, the route splits at it: grey for the road
              already covered, red for what is left. */}
          {tracking && driven.length >= 2 && (
            <Polyline
              positions={driven}
              pathOptions={{ color: '#a1a1aa', weight: 5, opacity: 0.8, dashArray: '2 8' }}
            />
          )}

          {/* Drawn twice: a wide pale casing under a solid core, so the thin
              line stays legible over dense streets at any zoom. */}
          {(tracking ? remaining : routeLine).length >= 2 && (
            <>
              <Polyline
                positions={tracking ? remaining : routeLine}
                pathOptions={{ color: '#fff', weight: 9, opacity: 0.9 }}
              />
              <Polyline
                positions={tracking ? remaining : routeLine}
                pathOptions={{
                  // Red for the drive itself, matching the fire marker at
                  // its head. Amber still marks an approximate line, because
                  // that is a warning about the geometry rather than a colour
                  // choice - it says the route follows the modelled grid and
                  // not the real streets.
                  color: result?.followsRealRoads ? '#dc2626' : '#f59e0b',
                  weight: 5,
                  opacity: 0.95,
                }}
              />
            </>
          )}

          {incident && (
            <Marker position={incident} icon={fireIcon}>
              <Popup>
                <PopupHeading heading="Fire location" tone="text-emergency-600" />
                <p className="mt-0.5 text-xs text-slate-800">
                  {sourceAddress || 'Entered location'}
                </p>
                <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                  {incident[0].toFixed(5)}, {incident[1].toFixed(5)}
                </p>
                {trip === TRIP.EN_ROUTE && (
                  <p className="mt-1 text-[11px] text-slate-600">
                    Truck {remainingKm.toFixed(1)} km away · {remainingMinutes.toFixed(1)} min
                  </p>
                )}
                {trip === TRIP.ARRIVED && (
                  <p className="mt-1 text-[11px] font-medium text-emerald-700">Truck on scene</p>
                )}
              </Popup>
            </Marker>
          )}

          {selected && (
            <Marker
              // The selected station's truck: at the station until tracking
              // starts, then driving the route to the fire.
              position={truckPosition ?? [selected.latitude, selected.longitude]}
              icon={selectedStationIcon}
              // Always drawn above the available and ruled-out stations, so the
              // chosen destination is never hidden under a neighbour.
              zIndexOffset={1000}
            >
              <Popup>
                <PopupHeading
                  heading={
                    trip === TRIP.EN_ROUTE
                      ? 'En route to fire'
                      : trip === TRIP.ARRIVED
                        ? 'Arrived at fire'
                        : 'Selected'
                  }
                  tone="text-emerald-700"
                />
                <p className="mt-0.5 text-xs font-semibold text-slate-900">{selected.name}</p>
                <p className="text-[11px] text-slate-500">{selected.address}</p>
                <dl className="mt-1.5 space-y-0.5 text-[11px]">
                  <div className="flex justify-between gap-3">
                    <dt className="text-slate-500">Fire trucks available</dt>
                    <dd className="font-medium text-slate-900">{selected.availableTrucks}</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-slate-500">Total fire trucks</dt>
                    <dd className="text-slate-800">{selected.totalTrucks}</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-slate-500">Status</dt>
                    <dd className="text-slate-800">{formatEnumLabel(selected.status)}</dd>
                  </div>
                </dl>
              </Popup>
            </Marker>
          )}

          {alternatives.map((station) => (
            <Marker
              key={station.id}
              position={[station.latitude, station.longitude]}
              icon={candidateStationIcon}
            >
              <Popup>
                <PopupHeading heading="Candidate" tone="text-info-700" />
                <p className="mt-0.5 text-xs font-semibold text-slate-900">{station.name}</p>
                <p className="text-[11px] text-slate-500">{station.address}</p>
              </Popup>
            </Marker>
          ))}

          {rejected.map((station) => (
            <Marker
              key={station.id}
              position={[station.latitude, station.longitude]}
              icon={rejectedStationIcon}
            >
              <Popup>
                <PopupHeading heading="Ruled out" tone="text-slate-500" />
                <p className="mt-0.5 text-xs font-semibold text-slate-900">{station.name}</p>
              </Popup>
            </Marker>
          ))}

          <FitBounds
            bounds={bounds}
            fallbackCenter={DEFAULT_CENTER}
            fallbackZoom={12}
            maxSpanDegrees={MAX_FIT_SPAN_DEGREES}
          />
        </MapContainer>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-slate-100 px-4 py-2.5 sm:px-5">
        <LegendMark label="Fire location" icon="fire" colour={MARKER_COLOURS.fire} size={18} />
        <EmojiMark label="Selected" svg={emojiPinSvg(22, FIREFIGHTER_EMOJI, { ring: MARKER_COLOURS.selected })} />
        <EmojiMark label="Available" svg={emojiPinSvg(20, FIRE_ENGINE_EMOJI, { ring: MARKER_COLOURS.candidate })} />
        <EmojiMark
          label="Ruled out"
          svg={emojiPinSvg(18, FIRE_ENGINE_EMOJI, { fill: MARKER_COLOURS.rejected, muted: true })}
        />

        {inView.truncated ? (
          <span className="ml-auto text-[11px] text-amber-700">
            {inView.total} in view, showing {inView.returned} — zoom in for the rest
          </span>
        ) : (
          <span className="ml-auto text-[11px] text-slate-400">
            Click a marker for details
          </span>
        )}
      </div>
    </section>
  )
}
