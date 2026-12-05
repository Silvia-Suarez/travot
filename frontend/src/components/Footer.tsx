const EXCHANGE_RATE_URL = 'https://www.exchangerate-api.com'

export function Footer() {
  return (
    <footer className="mt-auto border-t border-line/80 bg-paper-raised/70 px-4 py-6 text-sm text-ink-muted backdrop-blur-sm">
      <div className="mx-auto flex max-w-3xl flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <p className="font-display text-base font-semibold text-ink">Travot</p>
        <p className="leading-relaxed">
          Rates By{' '}
          <a
            href={EXCHANGE_RATE_URL}
            target="_blank"
            rel="noreferrer"
            className="font-medium underline-offset-2 hover:underline"
          >
            Exchange Rate API
          </a>
          {' · '}
          Weather data by{' '}
          <a
            href="https://open-meteo.com/"
            target="_blank"
            rel="noreferrer"
            className="font-medium underline-offset-2 hover:underline"
          >
            Open-Meteo
          </a>{' '}
          (CC BY 4.0)
        </p>
      </div>
    </footer>
  )
}
