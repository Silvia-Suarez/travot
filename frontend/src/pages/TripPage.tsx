import { Link, useParams } from 'react-router-dom'

export function TripPage() {
  const { id } = useParams()

  return (
    <section className="animate-fade-up space-y-4 rounded-3xl border border-line/80 bg-paper-raised/90 p-6 shadow-soft sm:p-8">
      <p className="text-xs font-semibold tracking-[0.14em] text-accent-deep uppercase">
        Generando
      </p>
      <h1 className="text-3xl font-extrabold sm:text-4xl">Preparando tu viaje</h1>
      <p className="max-w-xl text-ink-muted">
        El flujo en vivo (SSE) llega en el Sprint 1. Por ahora guardamos el
        borrador local del wizard
        {id ? (
          <>
            {' '}
            (<code className="rounded bg-accent-soft px-1.5 py-0.5 text-sm">{id}</code>)
          </>
        ) : null}
        .
      </p>
      <p className="text-sm text-ink-muted">
        TODO(s3): conectar con <code>POST /api/trips</code> y{' '}
        <code>GET /api/trips/:id/stream</code>.
      </p>
      <Link
        to="/"
        className="inline-flex rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-ink no-underline transition hover:bg-paper"
      >
        Volver al formulario
      </Link>
    </section>
  )
}
