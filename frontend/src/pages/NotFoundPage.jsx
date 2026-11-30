import { Link } from 'react-router-dom'

/** Anything that is not the dispatch console. */
export default function NotFoundPage() {
  return (
    <section className="card">
      <div className="card-body py-12 text-center">
        <p className="font-mono text-sm font-semibold text-slate-400">404</p>
        <h1 className="mt-1 text-lg font-bold text-slate-900">Page not found</h1>
        <p className="mt-1 text-sm text-slate-500">
          There is one page in this application, and this is not it.
        </p>
        <Link
          to="/"
          className="mt-4 inline-block rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800"
        >
          Back to dispatch
        </Link>
      </div>
    </section>
  )
}
