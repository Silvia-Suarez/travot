import { Wizard } from '../components/wizard/Wizard'

export function HomePage() {
  return (
    <div className="space-y-6">
      <div className="animate-fade-up space-y-3">
        <h1 className="sr-only">Planear un viaje</h1>
        <p className="max-w-2xl text-lg text-ink-muted sm:text-xl">
          Cuéntanos cómo quieres viajar y armamos un itinerario con horarios,
          enlaces de reserva y un desglose de presupuesto.
        </p>
      </div>
      <Wizard />
    </div>
  )
}
