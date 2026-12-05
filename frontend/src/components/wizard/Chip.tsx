type ChipProps = {
  label: string
  selected: boolean
  onClick: () => void
  disabled?: boolean
}

export function Chip({ label, selected, onClick, disabled }: ChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-pressed={selected}
      className={[
        'rounded-full border px-3.5 py-1.5 text-sm font-medium transition',
        'disabled:cursor-not-allowed disabled:opacity-40',
        selected
          ? 'border-accent bg-accent text-white shadow-soft'
          : 'border-line bg-paper-raised text-ink hover:border-accent/50 hover:bg-accent-soft/60',
      ].join(' ')}
    >
      {label}
    </button>
  )
}
