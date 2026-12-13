import { Link } from 'react-router-dom'

function NotFoundPage() {
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-24 text-center">
      <p className="text-sm font-medium uppercase tracking-widest text-emerald-400">
        404
      </p>
      <h1 className="text-3xl font-bold text-white">Page not found</h1>
      <p className="max-w-md text-slate-400">
        The page you are looking for does not exist in this phase of DevPilot
        AI.
      </p>
      <Link
        to="/"
        className="mt-2 rounded-lg bg-emerald-500 px-5 py-3 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400"
      >
        Back to home
      </Link>
    </div>
  )
}

export default NotFoundPage
