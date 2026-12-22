import { useEffect, useState } from 'react'

import { fetchSummary, fetchVerdicts } from './api.js'

const VERDICTS = [
    'in-use',
    'exposed-only',
    'dead',
    'insufficient-evidence',
    'unobservable',
]

export default function App() {
    const [windowDays, setWindowDays] = useState(30)
    const [filter, setFilter] = useState('')
    const [summary, setSummary] = useState(null)
    const [verdicts, setVerdicts] = useState([])
    const [error, setError] = useState('')
    const [loading, setLoading] = useState(true)

    // Runs after the first paint, and again whenever the window or filter change.
    useEffect(() => {
        let cancelled = false
        setLoading(true)
        setError('')

        Promise.all([fetchSummary(windowDays), fetchVerdicts(windowDays, filter)])
            .then(([summaryData, verdictData]) => {
                if (cancelled) return
                setSummary(summaryData)
                setVerdicts(verdictData)
            })
            .catch((err) => !cancelled && setError(err.message))
            .finally(() => !cancelled && setLoading(false))

        // Stops a slow earlier request overwriting a newer one.
        return () => {
            cancelled = true
        }
    }, [windowDays, filter])

    return (
        <div className="page">
            <h1>APIAttic</h1>
            <p className="sub">
                Which API fields are safe to remove, and how confident the evidence is.
            </p>

            {error && (
                <div className="error">
                    Could not reach the collector: {error}. Is it running on port 8000,
                    and is the API key in <code>.env.local</code> correct?
                </div>
            )}

            {summary && <Stats summary={summary} />}

            <div className="controls">
                <button className={filter === '' ? 'on' : ''} onClick={() => setFilter('')}>
                    all
                </button>
                {VERDICTS.map((name) => (
                    <button
                        key={name}
                        className={filter === name ? 'on' : ''}
                        onClick={() => setFilter(name)}
                    >
                        {name}
                    </button>
                ))}

                <select
                    value={windowDays}
                    onChange={(event) => setWindowDays(Number(event.target.value))}
                >
                    <option value={7}>last 7 days</option>
                    <option value={14}>last 14 days</option>
                    <option value={30}>last 30 days</option>
                    <option value={90}>last 90 days</option>
                </select>
            </div>

            {loading ? <p className="sub">Loading…</p> : <VerdictTable rows={verdicts} />}

            <p className="note">
                Confidence combines sampling coverage with the share of a route's
                consumers that name the fields they want. A consumer that requests whole
                payloads cannot be observed, so its routes stay inconclusive by design.
            </p>
        </div>
    )
}

function Stats({ summary }) {
    const cards = [
        { k: 'fields', n: summary.fields },
        { k: 'safe to remove', n: summary.safe_to_remove },
        ...VERDICTS.map((name) => ({ k: name, n: summary.verdicts[name] ?? 0 })),
    ]

    return (
        <div className="stats">
            {cards.map((card) => (
                <div className="stat" key={card.k}>
                    <div className="n">{card.n}</div>
                    <div className="k">{card.k}</div>
                </div>
            ))}
        </div>
    )
}

function VerdictTable({ rows }) {
    if (rows.length === 0) {
        return <p className="sub">Nothing matches this filter.</p>
    }

    return (
        <table>
            <thead>
                <tr>
                    <th>route</th>
                    <th>field</th>
                    <th>verdict</th>
                    <th>confidence</th>
                    <th>recommendation</th>
                </tr>
            </thead>
            <tbody>
                {rows.map((row) => (
                    <tr key={`${row.method} ${row.route} ${row.path}`}>
                        <td>
                            <code>
                                {row.method} {row.route}
                            </code>
                        </td>
                        <td>
                            <code>{row.path}</code>
                        </td>
                        <td>
                            <span className={`tag ${row.verdict}`}>{row.verdict}</span>
                        </td>
                        <td>{row.confidence.toFixed(2)}</td>
                        <td className="rec">{row.recommendation}</td>
                    </tr>
                ))}
            </tbody>
        </table>
    )
}
