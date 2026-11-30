import { useEffect, useState } from 'react'

/** Thin rule between the header's readouts. */
function Divider() {
  return <span className="text-slate-600" aria-hidden="true">|</span>
}

/**
 * The wall clock in the header.
 *
 * A dispatch log is written in local time, so the operator needs the same clock
 * the record will be timestamped against. Shown as a 12-hour clock with AM/PM. Date and weekday sit beside it because
 * a shift that crosses midnight makes "which day is this" a real question.
 */
export default function Clock() {
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    // Aligned to the next whole second, so the display does not sit visibly
    // behind the system clock by whatever fraction the mount happened on.
    let interval
    const align = setTimeout(() => {
      setNow(new Date())
      interval = setInterval(() => setNow(new Date()), 1000)
    }, 1000 - (Date.now() % 1000))

    return () => {
      clearTimeout(align)
      if (interval) clearInterval(interval)
    }
  }, [])

  return (
    <div className="hidden items-center gap-3 text-[11px] text-slate-300 sm:flex">
      <Divider />
      <span className="font-mono tabular-nums text-white">
        {now.toLocaleTimeString('en-US', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
          hour12: true,
        })}
      </span>
      <Divider />
      <span className="tabular-nums">
        {now.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })}
      </span>
      <Divider />
      <span>{now.toLocaleDateString([], { weekday: 'long' })}</span>
    </div>
  )
}
