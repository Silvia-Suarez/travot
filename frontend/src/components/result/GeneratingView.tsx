import type { ProgressEvent } from '../../lib/schemas'

type GeneratingViewProps = {
  steps: ProgressEvent[]
  liveWarnings: string[]
  error?: string | null
}

export function GeneratingView({
  steps,
  liveWarnings,
  error,
}: GeneratingViewProps) {
  const latest = [...steps].reverse().find((step) => step.status === 'started')

  return (
    <section className="animate-fade-up space-y-5 rounded-3xl border border-line/80 bg-paper-raised/90 p-6 shadow-soft sm:p-8">
      <p className="text-xs font-semibold tracking-[0.14em] text-accent-deep uppercase">
        Generando
      </p>
      <h1 className="text-3xl font-extrabold sm:text-4xl">Preparando tu viaje</h1>
      <p className="text-ink-muted">
        {latest?.message ?? 'Conectando con el planificador…'}
      </p>

      <ol className="space-y-2">
        {steps.map((step, index) => (
          <li
            key={`${step.step}-${step.status}-${index}`}
            className="flex items-center gap-3 text-sm"
          >
            <span
              className={[
                'inline-flex size-2.5 rounded-full',
                step.status === 'done'
                  ? 'bg-accent'
                  : step.status === 'failed'
                    ? 'bg-danger'
                    : 'bg-accent/50',
              ].join(' ')}
              aria-hidden
            />
            <span className={step.status === 'started' ? 'font-semibold text-ink' : 'text-ink-muted'}>
              {step.message}
            </span>
          </li>
        ))}
      </ol>

      {liveWarnings.length > 0 ? (
        <ul className="space-y-1 rounded-xl bg-warm/80 p-3 text-sm text-ink">
          {liveWarnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      ) : null}

      {error ? (
        <p className="rounded-xl border border-danger/30 bg-danger/5 p-3 text-sm text-danger">
          {error}
        </p>
      ) : null}
    </section>
  )
}
