import { Link } from 'react-router-dom'

const capabilities = [
  {
    title: 'Understand repositories',
    description:
      'Explore a GitHub codebase and build a mental model of its structure.',
  },
  {
    title: 'Investigate bugs',
    description:
      'Trace failures through the codebase and collect the evidence that matters.',
  },
  {
    title: 'Find root causes',
    description:
      'Turn symptoms into a probable root cause backed by code references.',
  },
  {
    title: 'Suggest fixes & tests',
    description:
      'Propose code changes and generate unit tests to validate them.',
  },
]

const services = [
  { name: 'Frontend', detail: 'React + Vite', port: '5173' },
  { name: 'Backend', detail: 'Spring Boot', port: '8080' },
  { name: 'AI Engine', detail: 'FastAPI', port: '8000' },
]

function HomePage() {
  return (
    <div className="space-y-16">
      <section className="space-y-6">
        <span className="inline-flex rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
          Phase 1 &middot; Foundation
        </span>
        <h1 className="max-w-3xl text-4xl font-bold tracking-tight text-white sm:text-5xl">
          Your autonomous software engineering assistant.
        </h1>
        <p className="max-w-2xl text-lg text-slate-400">
          DevPilot AI helps developers understand repositories, investigate
          bugs, identify root causes, and generate fixes with tests. This phase
          establishes the three services and the communication path between
          them.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/health"
            className="rounded-lg bg-emerald-500 px-5 py-3 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400"
          >
            Check system health
          </Link>
          <a
            href="#architecture"
            className="rounded-lg border border-slate-700 px-5 py-3 text-sm font-semibold text-slate-200 transition-colors hover:border-slate-500 hover:text-white"
          >
            View architecture
          </a>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        {capabilities.map((capability) => (
          <article
            key={capability.title}
            className="rounded-xl border border-slate-800 bg-slate-900/50 p-6"
          >
            <h2 className="text-base font-semibold text-white">
              {capability.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              {capability.description}
            </p>
          </article>
        ))}
      </section>

      <section id="architecture" className="space-y-6">
        <div>
          <h2 className="text-2xl font-semibold text-white">Service topology</h2>
          <p className="mt-2 text-sm text-slate-400">
            Requests flow from the React client to Spring Boot, and from Spring
            Boot to the Python AI engine.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          {services.map((service, index) => (
            <div
              key={service.name}
              className="relative rounded-xl border border-slate-800 bg-slate-900/50 p-6"
            >
              <p className="text-xs font-medium uppercase tracking-wider text-emerald-400">
                Service {index + 1}
              </p>
              <h3 className="mt-2 text-lg font-semibold text-white">
                {service.name}
              </h3>
              <p className="mt-1 text-sm text-slate-400">{service.detail}</p>
              <p className="mt-4 font-mono text-xs text-slate-500">
                localhost:{service.port}
              </p>
              {index < services.length - 1 ? (
                <span
                  aria-hidden="true"
                  className="absolute -right-3 top-1/2 hidden -translate-y-1/2 text-slate-600 sm:block"
                >
                  &rarr;
                </span>
              ) : null}
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

export default HomePage
