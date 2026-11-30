/**
 * Single place where environment variables are read and defaulted.
 *
 * Importing `import.meta.env` directly from components makes them hard to test
 * and hides typos, so every variable is funnelled through this module.
 */
export const env = {
  // Empty string means "same origin", which routes through the Vite dev proxy.
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? '',
  apiPrefix: import.meta.env.VITE_API_PREFIX ?? '/api/v1',
  apiTimeout: Number(import.meta.env.VITE_API_TIMEOUT ?? 10000),
  isDev: import.meta.env.DEV,
}

/** Full base URL every API call is built on, e.g. `http://localhost:8080/api/v1`. */
export const API_URL = `${env.apiBaseUrl}${env.apiPrefix}`
