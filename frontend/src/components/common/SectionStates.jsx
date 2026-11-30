import Icon from './Icon'

/**
 * The four states every section can be in, drawn identically everywhere.
 *
 * Shared rather than repeated so a loading panel looks the same wherever it
 * appears, and so no section quietly renders nothing when a fetch fails.
 */

/** Before the dispatcher has given the page enough to work with. */
export function IdleState({ children }) {
  return (
    <p className="animate-fade-in py-6 text-center text-sm text-slate-500">{children}</p>
  )
}

/**
 * A skeleton rather than a spinner: it holds the height the content will take,
 * so the page does not jump when the answer arrives.
 */
export function LoadingState({ lines = 3, label = 'Loading' }) {
  return (
    <div role="status" aria-label={label} className="space-y-2 py-1">
      {Array.from({ length: lines }, (_, index) => (
        <div
          key={index}
          className="h-4 animate-pulse rounded bg-slate-100"
          // Ragged widths read as text; equal bars read as a table.
          style={{ width: `${100 - index * 12}%` }}
        />
      ))}
      <span className="sr-only">{label}</span>
    </div>
  )
}

/** A failure, with the way to try again attached to it. */
export function ErrorState({ message, code, onRetry }) {
  return (
    <div role="alert" className="animate-rise-in rounded-lg bg-emergency-50 px-3 py-2.5">
      <p className="flex items-start gap-2 text-sm text-emergency-700">
        <Icon name="triangleExclamation" className="mt-0.5 h-4 w-4 shrink-0" />
        <span>{message}</span>
      </p>
      {code && (
        <p className="mt-1 pl-6 font-mono text-[11px] text-emergency-600">{code}</p>
      )}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-2 ml-6 rounded-md border border-emergency-200 bg-white px-2.5 py-1 text-[11px] font-medium text-emergency-700 transition hover:bg-emergency-50"
        >
          Try again
        </button>
      )}
    </div>
  )
}

/**
 * A search that ran and found nothing.
 *
 * Distinct from an error on purpose: "no station can take this case" is an
 * answer, and presenting it as a failure would suggest retrying might help.
 */
export function NoResultState({ title, detail }) {
  return (
    <div className="animate-rise-in rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5">
      <p className="text-sm font-medium text-amber-900">{title}</p>
      {detail && <p className="mt-0.5 text-xs text-amber-800">{detail}</p>}
    </div>
  )
}
