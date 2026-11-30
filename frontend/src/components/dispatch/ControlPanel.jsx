import { ALGORITHMS } from '../../constants/algorithms'
import Icon from '../common/Icon'
import LocationControls from '../location/LocationControls'
import { useLocation } from '../../context/LocationContext'
import { DEFAULT_ALGORITHM, STATUS, useRoute } from '../../context/RouteContext'

function Field({ id, label, value, onChange, options, disabled, hint }) {
  return (
    <div>
      <label htmlFor={id} className="field-label">
        {label}
      </label>
      <select
        id={id}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        className="field-input field-select"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      {hint && <p className="mt-1 text-[11px] text-slate-400">{hint}</p>}
    </div>
  )
}

/**
 * Everything the dispatcher sets: the fire location, the routing algorithm,
 * and the one button that runs the search.
 *
 * Sits in the sidebar on a desktop and at the top on a phone — the inputs come
 * first either way, because nothing else on the page means anything until they
 * are filled in.
 */
export default function ControlPanel() {
  const { hasLocation, clearLocation } = useLocation()
  const {
    algorithm, setAlgorithm,
    status, loading, findRoute, reset, result, error,
  } = useRoute()

  const searched = result !== null || error !== null

  // Back to a blank form: no result, default algorithm, and no location -
  // which also empties the address box and both coordinate fields.
  const resetAll = () => {
    reset()
    setAlgorithm(DEFAULT_ALGORITHM)
    clearLocation()
  }

  return (
    <section className="card">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-3 sm:px-5">
        <h2 className="card-title">Incident Setup</h2>
        <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500">
          <Icon name="fire" className="h-3.5 w-3.5 text-emergency-600" />
          New call
        </span>
      </div>

      <div className="card-body space-y-4">
        <LocationControls />

        <div className="border-t border-slate-100 pt-4">
          <Field
            id="routing-algorithm"
            label="Routing algorithm"
            value={algorithm}
            onChange={setAlgorithm}
            options={ALGORITHMS}
            disabled={loading}
          />
        </div>

        <div className="space-y-2 border-t border-slate-100 pt-4">
          {/* One row. Reset only appears once there is something to clear, and
              takes just the width of its label - the search is the action being
              reached for, so it keeps the rest. `items-stretch` matches their
              heights despite the two button classes having different padding. */}
          <div className="flex items-stretch gap-2">
            {searched && (
              <button
                type="button"
                onClick={resetAll}
                disabled={loading}
                className="btn-secondary shrink-0"
              >
                Reset
              </button>
            )}

            <button
              type="button"
              onClick={findRoute}
              disabled={loading || !hasLocation}
              title={hasLocation ? undefined : 'Set the location first'}
              className="btn-primary flex-1"
            >
              <Icon name="route" className={`h-4 w-4 ${loading ? 'animate-pulse' : ''}`} />
              {loading ? 'Finding best route…' : 'Find Best Route'}
            </button>
          </div>

          {status === STATUS.IDLE && (
            <p className="text-center text-[11px] text-slate-500">
              Set a location to enable the search.
            </p>
          )}
        </div>
      </div>
    </section>
  )
}
