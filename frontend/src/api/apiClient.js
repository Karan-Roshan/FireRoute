import axios from 'axios'
import { API_URL, env } from '../config/env'

/** Shared axios instance for every backend call. */
const apiClient = axios.create({
  baseURL: API_URL,
  timeout: env.apiTimeout,
  headers: { 'Content-Type': 'application/json' },
})

// Response: unwrap the backend's ApiResponse envelope and normalise errors, so
// components always receive either the payload or an Error with a usable message.
apiClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const payload = error.response?.data
    const message =
      payload?.message ||
      error.message ||
      'Unable to reach the server. Please try again.'

    return Promise.reject(
      Object.assign(new Error(message), {
        status: error.response?.status ?? 0,
        // Stable identifier for the failure. Callers branch on this rather than
        // matching the message text.
        code: payload?.code ?? null,
        fieldErrors: payload?.fieldErrors ?? null,
        // Structured context a message cannot carry - which stations were
        // ruled out and why, for example.
        details: payload?.details ?? null,
      }),
    )
  },
)

export default apiClient
