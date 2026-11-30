import React from 'react'
import ReactDOM from 'react-dom/client'

// Self-hosted rather than fetched from a font CDN: a dispatch console should
// not depend on a third party being reachable to render legibly, and the
// variable files carry every weight the UI uses in one download each.
import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'

import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
