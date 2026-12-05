import { Link, useParams } from 'react-router-dom'

export function SharedTripPage() {
  const { shareId } = useParams()

  return (
    <section className="animate-fade-up space-y-4 rounded-3xl border border-line/80 bg-paper-raised/90 p-6 shadow-soft sm:p-8">
      <p className="text-xs font-semibold tracking-[0.14em] text-accent-deep uppercase">
        Enlace compartido
      </p>
      <h1 className="text-3xl font-extrabold sm:text-4xl">Viaje compartido</h1>
      <p className="max-w-xl text-ink-muted">
        La vista de solo lectura para{' '}
        <code className="rounded bg-accent-soft px-1.5 py-0.5 text-sm">
          {shareId ?? '…'}
        </code>{' '}
        se completa en el Sprint 2.
      </p>
      <p className="text-sm text-ink-muted">
        TODO(s3): cargar <code>GET /api/shared/:shareId</code>.
      </p>
      <Link
        to="/"
        className="inline-flex rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-ink no-underline transition hover:bg-paper"
      >
        Planear un viaje nuevo
      </Link>
    </section>
  )
}
