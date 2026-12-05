import { Link, Outlet } from 'react-router-dom'
import { Footer } from './Footer'

export function Layout() {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="px-4 pt-6 sm:pt-8">
        <div className="mx-auto flex max-w-3xl items-baseline justify-between gap-4">
          <Link
            to="/"
            className="font-display text-2xl font-extrabold tracking-tight text-ink no-underline sm:text-3xl"
          >
            Travot
          </Link>
          <p className="hidden text-sm text-ink-muted sm:block">
            Itinerarios con presupuesto claro
          </p>
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-8 sm:py-10">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
