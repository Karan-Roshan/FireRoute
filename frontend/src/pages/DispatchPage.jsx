import AlternativeStationsSection from '../components/dispatch/AlternativeStationsSection'
import ControlPanel from '../components/dispatch/ControlPanel'
import DispatchHeading from '../components/dispatch/DispatchHeading'
import StationPanel from '../components/stations/StationPanel'
import LiveStatusPanel from '../components/dispatch/LiveStatusPanel'
import RouteMap from '../components/map/RouteMap'
import RouteResultSection from '../components/dispatch/RouteResultSection'

/**
 * The single page — the whole application.
 *
 * Two columns on a desktop: the inputs stay put on the left while the map and
 * results scroll on the right, so a dispatcher can change the algorithm without
 * scrolling back up. Below `lg` it collapses to one column in the order the
 * work happens: enter the emergency, see it on the map, read the result.
 *
 * Nothing here fetches. Every panel reads the shared context state provided in
 * `App`, which is why one search updates the entire page at once.
 */
export default function DispatchPage() {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(320px,380px)_minmax(0,1fr)] lg:gap-5">
      {/* LEFT on desktop, TOP on mobile: everything the dispatcher types.

          Pinned, so the inputs stay put while the results scroll - but pinning
          alone strands anything past the fold: the page scroll moves the right
          column, so a sidebar taller than the viewport can never be scrolled to
          its end. Capping it at the visible height and giving it its own scroll
          keeps both properties, and `overscroll-contain` stops reaching the
          bottom from carrying on into the page behind it.

          Below `lg` none of this applies: the column is not pinned there and
          the page scroll already reaches everything.

          The page title sits in the right column, not above both: anything
          above the sidebar starts it lower than its pinned position, so the
          capped height runs off the bottom of the screen until the page is
          scrolled, leaving the last panel out of reach. `top` matches where
          the sidebar already starts (72px header + 24px padding), so it never
          shifts. */}
      <aside className="space-y-4 lg:sticky lg:top-[96px] lg:max-h-[calc(100dvh-112px)] lg:self-start lg:overflow-y-auto lg:overscroll-contain lg:pr-1 pane-scroll">
        <ControlPanel />
        <LiveStatusPanel />
      </aside>

      {/* RIGHT: the map and everything the search produces. */}
      <div className="min-w-0 space-y-4 lg:space-y-5">
        <DispatchHeading />
        <RouteMap />
        <RouteResultSection />

        <AlternativeStationsSection />

        <StationPanel />
      </div>
    </div>
  )
}
