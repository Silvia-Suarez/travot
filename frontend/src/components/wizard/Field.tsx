import type { ReactNode } from 'react'

type FieldProps = {
  id: string
  label: string
  hint?: string
  children: ReactNode
}

export function Field({ id, label, hint, children }: FieldProps) {
  return (
    <div className="space-y-2">
      <label htmlFor={id} className="block text-sm font-semibold text-ink">
        {label}
      </label>
      {children}
      {hint ? <p className="text-xs text-ink-muted">{hint}</p> : null}
    </div>
  )
}

export const inputClassName =
  'w-full rounded-xl border border-line bg-paper-raised px-3.5 py-2.5 text-base text-ink shadow-soft outline-none transition placeholder:text-ink-muted/70 focus:border-accent'
