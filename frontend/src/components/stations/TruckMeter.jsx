/**
 * A station's fire trucks as one bar: how many are free out of the fleet.
 *
 * @param {{ total: number, available: number }} props
 */
export default function TruckMeter({ total = 0, available = 0 }) {
  // A station can report zero trucks; dividing by it would render NaN%.
  const safeTotal = Math.max(total, 1)
  const freePercent = Math.min(100, (available / safeTotal) * 100)

  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between gap-2">
        <span className="text-[11px] font-medium text-slate-500">Fire trucks</span>
        <span className="text-[11px] tabular-nums text-slate-600">
          <span className="font-semibold text-slate-900">{available}</span> available
          <span className="mx-1 text-slate-300">·</span>
          {total} total
        </span>
      </div>

      <div
        className="relative h-2 w-full overflow-hidden rounded-full bg-slate-100"
        role="img"
        aria-label={`${available} of ${total} fire trucks available`}
      >
        <div
          className="absolute inset-y-0 left-0 rounded-full bg-emergency-500"
          style={{ width: `${freePercent}%` }}
        />
      </div>
    </div>
  )
}
