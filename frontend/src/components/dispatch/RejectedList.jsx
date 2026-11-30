/**
 * Fire stations that were ruled out, with the reason on each.
 *
 * Shown whether the search succeeded or failed. Seeing that the nearest
 * station was skipped, and why, is what makes the selection trustworthy rather
 * than opaque — and when nothing qualifies, it is the whole explanation.
 */
export default function RejectedList({ items }) {
  if (!items?.length) return null

  return (
    <div className="mt-4">
      <h3 className="mb-2 text-xs font-semibold tracking-wide text-slate-500">
        Ruled out ({items.length})
      </h3>
      <div className="space-y-1.5">
        {items.map((item) => {
          // Succeeded: {station, reasons[{code,message}], unreachable}
          // Failed:    {id, name, availableTrucks, reasons[code], unreachable}
          const name = item.station?.name ?? item.name
          const trucks = item.station?.availableTrucks ?? item.availableTrucks
          const reasons = (item.reasons ?? []).map((reason) =>
            typeof reason === 'string' ? { code: reason, message: reason } : reason,
          )

          return (
            <div
              key={item.station?.id ?? item.id ?? name}
              className="flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2"
            >
              <span className="min-w-0 flex-1 truncate text-xs font-medium text-slate-500">
                {name}
              </span>

              {trucks != null && (
                <span className="shrink-0 text-[11px] tabular-nums text-slate-400">
                  {trucks} {trucks === 1 ? 'fire truck' : 'fire trucks'}
                </span>
              )}

              {/* Unreachable is a different failure from unsuitable: the
                  station qualified, the road network just could not get there. */}
              {item.unreachable && (
                <span className="shrink-0 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                  No route
                </span>
              )}

              {reasons.map((reason) => (
                <span
                  key={reason.code}
                  className="shrink-0 rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-medium text-slate-600"
                >
                  {reason.message}
                </span>
              ))}
            </div>
          )
        })}
      </div>
    </div>
  )
}
