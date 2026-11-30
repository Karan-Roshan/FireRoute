import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppLayout from './components/layout/AppLayout'
import DispatchPage from './pages/DispatchPage'
import NotFoundPage from './pages/NotFoundPage'
import { LocationProvider } from './context/LocationContext'
import { RouteProvider } from './context/RouteContext'
import { TrackingProvider } from './context/TrackingContext'

/**
 * Application root: routing, and the providers every panel reads.
 *
 * The nesting is a dependency order, not a preference. The location is what a
 * route is computed from, and the route is what a trip is tracked against - so
 * each provider sits inside the one it consumes.
 */
export default function App() {
  return (
    <BrowserRouter>
      <LocationProvider>
        <RouteProvider>
          <TrackingProvider>
            <AppLayout>
              <Routes>
                <Route path="/" element={<DispatchPage />} />
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </AppLayout>
          </TrackingProvider>
        </RouteProvider>
      </LocationProvider>
    </BrowserRouter>
  )
}
