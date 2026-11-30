import { useState } from 'react'
import TruckMeter from './TruckMeter'
import { formatEnumLabel } from '../../utils/formatters'

const STATUS_TONE = {
  ACTIVE: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  FULL: 'bg-amber-50 text-amber-700 ring-amber-200',
  INACTIVE: 'bg-slate-100 text-slate-500 ring-slate-200',
}

/**
 * One station.
 *
 * Unsuitable stations stay on the page, dimmed and annotated with why they
 * were rejected - a dispatcher needs to see that the nearest station was
 * skipped for lack of a truck, not just that it disappeared.
 */
export default function StationCard({ station, onUpdateAvailability }) {
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)

  const suitable = station.is_suitable

  // The backend requires available <= total.
  const trucks = (count) => ({ available_trucks: count })

  const applyChange = async (changes) => {
    setBusy(true)
    setActionError(null)
    try {
      await onUpdateAvailability(station.id, changes)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <article
      className={`flex h-full min-h-[260px] flex-col rounded-xl border bg-white p-5 shadow-sm transition hover:border-slate-300 hover:shadow-md ${
        suitable ? 'border-slate-200' : 'border-slate-200 bg-slate-50/60'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        {/* Shown in full - nothing is cut off. Cards still match in height
            because each grid row stretches to its tallest card, and the meter
            and controls are pinned to the bottom so they line up across a row. */}
        <div className={`min-w-0 ${suitable ? '' : 'opacity-70'}`}>
          <h3
            className="text-sm font-semibold leading-snug text-slate-900"
          >
            {station.name}
          </h3>
          <p
            className="mt-1 text-xs leading-5 text-slate-600"
          >
            {station.address}
          </p>
          <p className="mt-1.5 font-mono text-[11px] text-slate-500">
            {station.latitude.toFixed(4)}, {station.longitude.toFixed(4)}
          </p>
        </div>

        <div className="flex shrink-0 flex-col items-end gap-1.5">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${
              suitable
                ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                : 'bg-emergency-50 text-emergency-700 ring-emergency-200'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${suitable ? 'bg-emerald-500' : 'bg-emergency-500'}`}
              aria-hidden="true"
            />
            {suitable ? 'Suitable' : 'Not suitable'}
          </span>

          <span
            className={`rounded-md px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${
              STATUS_TONE[station.status] ?? STATUS_TONE.INACTIVE
            }`}
          >
            {formatEnumLabel(station.status)}
          </span>
        </div>
      </div>

      <div className={`mt-auto pt-4 ${suitable ? '' : 'opacity-70'}`}>
        <TruckMeter total={station.total_trucks} available={station.available_trucks} />
      </div>

      {!suitable && station.unmet_requirements?.length > 0 && (
        <ul className="mt-3 space-y-1 rounded-lg bg-emergency-50 px-3 py-2">
          {station.unmet_requirements.map((reason) => (
            <li
              key={reason.code}
              className="flex items-start gap-1.5 text-[11px] leading-relaxed text-emergency-700"
            >
              <span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-emergency-500" aria-hidden="true" />
              {reason.message}
            </li>
          ))}
        </ul>
      )}

      {/* Quick capacity edits, hitting PATCH /fire-stations/{id}/availability. Free
          trucks are stored as the station's available count. */}
      <div className="mt-4 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-3.5">
        <span className="mr-auto text-[11px] font-medium text-slate-600">Available fire trucks</span>

        <button
          type="button"
          disabled={busy || station.available_trucks <= 0}
          onClick={() => applyChange(trucks(station.available_trucks - 1))}
          className="h-6 w-6 rounded-md border border-slate-200 text-xs font-medium text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
          aria-label={`One fewer fire truck available at ${station.name}`}
        >
          −
        </button>
        <button
          type="button"
          disabled={busy || station.available_trucks >= station.total_trucks}
          onClick={() => applyChange(trucks(station.available_trucks + 1))}
          className="h-6 w-6 rounded-md border border-slate-200 text-xs font-medium text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
          aria-label={`One more fire truck available at ${station.name}`}
        >
          +
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={() =>
            applyChange({ status: station.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE' })
          }
          className="ml-1.5 rounded-md border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {station.status === 'ACTIVE' ? 'Close' : 'Reopen'}
        </button>
      </div>

      {actionError && <p className="mt-2 text-[11px] text-emergency-600">{actionError}</p>}
    </article>
  )
}
