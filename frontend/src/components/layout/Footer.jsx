import Icon from '../common/Icon'

/** Footer, with the attribution the map tiles require. */
export default function Footer() {
  return (
    <footer className="border-t border-white/5 bg-slate-950">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center gap-x-4 gap-y-1 px-4 py-4 text-[11px] text-slate-400 sm:px-6">
        <span className="inline-flex items-center gap-1.5 font-semibold uppercase tracking-wider text-slate-300">
          <Icon name="fire" className="h-3.5 w-3.5 text-fire-500" />
          FireRoute
        </span>
        <span className="text-slate-500">Fire &amp; rescue dispatch</span>
        <span className="ml-auto">
          Map data ©{' '}
          <a
            href="https://www.openstreetmap.org/copyright"
            className="underline underline-offset-2 transition hover:text-white"
            target="_blank"
            rel="noreferrer"
          >
            OpenStreetMap
          </a>{' '}
          · Routing by Open Source Routing Machine (OSRM)
        </span>
      </div>
    </footer>
  )
}
