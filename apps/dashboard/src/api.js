// All calls to the collector live here, so no component knows about HTTP.
//
// The API key is read from .env.local and ends up in the browser bundle.
// Acceptable for local development, NOT acceptable in production: a deployed
// dashboard needs a login and a short-lived read-only token issued by the
// server. Recorded as a known limitation.

const BASE = import.meta.env.VITE_APIATTIC_URL ?? 'http://127.0.0.1:8000'
const KEY = import.meta.env.VITE_APIATTIC_KEY ?? ''

async function get(path, params = {}) {
    const url = new URL(BASE + path)
    for (const [name, value] of Object.entries(params)) {
        if (value !== undefined && value !== null && value !== '') {
            url.searchParams.set(name, value)
        }
    }

    const response = await fetch(url, { headers: { 'X-API-Key': KEY } })
    if (!response.ok) {
        throw new Error(`${response.status} ${response.statusText}`)
    }
    return response.json()
}

export const fetchSummary = (windowDays) =>
    get('/v1/summary', { window_days: windowDays })

export const fetchVerdicts = (windowDays, verdict) =>
    get('/v1/verdicts', { window_days: windowDays, verdict })
