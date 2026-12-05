import { WIZARD_STEPS } from '../../lib/tripForm'

type ProgressBarProps = {
  step: number
}

export function ProgressBar({ step }: ProgressBarProps) {
  return (
    <nav aria-label="Progreso del formulario" className="mb-8">
      <ol className="grid grid-cols-4 gap-2">
        {WIZARD_STEPS.map((item) => {
          const active = item.id === step
          const done = item.id < step
          return (
            <li key={item.id} className="min-w-0">
              <div
                className={[
                  'h-1.5 rounded-full transition-colors duration-300',
                  done || active ? 'bg-accent' : 'bg-line',
                ].join(' ')}
              />
              <p
                className={[
                  'mt-2 truncate text-xs font-medium sm:text-sm',
                  active ? 'text-accent-deep' : 'text-ink-muted',
                ].join(' ')}
              >
                <span className="sr-only">Paso {item.id}: </span>
                {item.title}
              </p>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
