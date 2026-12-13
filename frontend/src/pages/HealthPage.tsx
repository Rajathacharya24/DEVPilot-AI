import StatusBadge from '../components/StatusBadge'
import { useHealthCheck } from '../hooks/useHealthCheck'
import { API_BASE_URL } from '../services/apiClient'
import type { ServiceStatus } from '../types/health'

function HealthPage() {
  const { backend, aiEngine, loading, lastChecked, refresh } = useHealthCheck()

  const backendStatus: ServiceStatus = backend.data?.status ?? 'UNKNOWN'
  const aiEngineStatus: ServiceStatus = aiEngine.data?.status ?? 'UNKNOWN'

  return (
    <div className="space-y-10">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white">
            System health
          </h1>
          <p className="mt-2 max-w-2xl text-slate-400">
            Live connectivity checks from the browser to Spring Boot, and from
            Spring Boot to the Python AI engine.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={loading}
          className="inline-flex items-center justify-center rounded-lg bg-emerald-500 px-5 py-3 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? 'Checking...' : 'Refresh status'}
        </button>
      </header>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-white">
                Spring Boot backend
              </h2>
              <p className="mt-1 font-mono text-xs text-slate-500">
                {API_BASE_URL}/health
              </p>
            </div>
            <StatusBadge status={backendStatus} />
          </div>

          <dl className="mt-6 space-y-3 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-slate-500">Service</dt>
              <dd className="font-mono text-slate-200">
                {backend.data?.service ?? '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-slate-500">Reachable</dt>
              <dd className="text-slate-200">
                {backend.data ? 'Yes' : 'No'}
              </dd>
            </div>
          </dl>

          {backend.error ? (
            <p className="mt-4 rounded-lg border border-red-500/20 bg-red-500/5 px-3 py-2 text-sm text-red-300">
              {backend.error}
            </p>
          ) : null}
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-white">
                Python AI engine
              </h2>
              <p className="mt-1 font-mono text-xs text-slate-500">
                {(aiEngine.data?.aiEngineUrl ?? 'http://localhost:8000') +
                  '/health'}
              </p>
            </div>
            <StatusBadge status={aiEngineStatus} />
          </div>

          <dl className="mt-6 space-y-3 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-slate-500">Checked via</dt>
              <dd className="font-mono text-slate-200">
                {aiEngine.data?.service ?? 'spring-boot-backend'}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-slate-500">Latency</dt>
              <dd className="text-slate-200">
                {aiEngine.data?.latencyMs != null
                  ? `${aiEngine.data.latencyMs} ms`
                  : '—'}
              </dd>
            </div>
          </dl>

          {aiEngine.error ? (
            <p className="mt-4 rounded-lg border border-red-500/20 bg-red-500/5 px-3 py-2 text-sm text-red-300">
              {aiEngine.error}
            </p>
          ) : null}

          {aiEngine.data?.status === 'DOWN' && aiEngine.data.error ? (
            <p className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-sm text-amber-300">
              {aiEngine.data.error}
            </p>
          ) : null}
        </section>
      </div>

      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h2 className="text-sm font-semibold text-white">Diagnostics</h2>
        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-slate-500">API base URL</dt>
            <dd className="mt-1 font-mono text-xs text-slate-200">
              {API_BASE_URL}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Last checked</dt>
            <dd className="mt-1 text-slate-200">
              {lastChecked ? lastChecked.toLocaleTimeString() : '—'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Overall</dt>
            <dd className="mt-1">
              <StatusBadge
                status={
                  backendStatus === 'UP' && aiEngineStatus === 'UP'
                    ? 'UP'
                    : backendStatus === 'UP'
                      ? 'UNKNOWN'
                      : 'DOWN'
                }
              />
            </dd>
          </div>
        </dl>
      </section>
    </div>
  )
}

export default HealthPage
