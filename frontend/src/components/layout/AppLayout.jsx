import Footer from './Footer'
import Header from './Header'

/**
 * Page shell: header, content, footer.
 *
 * Wide by design — the layout puts controls beside the map on a desktop, and
 * that needs room. Narrow screens collapse to a single column.
 */
export default function AppLayout({ children }) {
  return (
    <div className="flex min-h-full flex-col bg-slate-100">
      <Header />
      <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-4 sm:px-6 sm:py-6">
        {children}
      </main>
      <Footer />
    </div>
  )
}
