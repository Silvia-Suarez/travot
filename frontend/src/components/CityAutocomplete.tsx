import { useEffect, useId, useState } from 'react'
import { geocodeCities } from '../lib/api'
import type { CityRef } from '../lib/schemas'
import { Field, inputClassName } from './wizard/Field'

type CityAutocompleteProps = {
  id?: string
  label: string
  hint?: string
  value: string
  selected?: CityRef | null
  onQueryChange: (query: string) => void
  onSelect: (city: CityRef) => void
  placeholder?: string
}

export function CityAutocomplete({
  id,
  label,
  hint,
  value,
  selected,
  onQueryChange,
  onSelect,
  placeholder,
}: CityAutocompleteProps) {
  const autoId = useId()
  const fieldId = id ?? autoId
  const listId = `${fieldId}-suggestions`
  const [options, setOptions] = useState<CityRef[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)

  const query = value.trim()
  const locked = Boolean(selected && selected.name === query)
  const canSearch = query.length >= 2 && !locked
  const shownOptions = canSearch ? options : []

  useEffect(() => {
    if (!canSearch) return

    let cancelled = false
    const timer = window.setTimeout(() => {
      void (async () => {
        setLoading(true)
        try {
          const results = await geocodeCities(query)
          if (!cancelled) {
            setOptions(results)
            setOpen(true)
          }
        } catch {
          if (!cancelled) setOptions([])
        } finally {
          if (!cancelled) setLoading(false)
        }
      })()
    }, 220)

    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [canSearch, query])

  return (
    <Field id={fieldId} label={label} hint={hint}>
      <div className="relative">
        <input
          id={fieldId}
          role="combobox"
          aria-expanded={open && shownOptions.length > 0}
          aria-controls={listId}
          aria-autocomplete="list"
          className={inputClassName}
          value={value}
          placeholder={placeholder}
          autoComplete="off"
          onChange={(event) => {
            onQueryChange(event.target.value)
            setOpen(true)
          }}
          onBlur={() => {
            window.setTimeout(() => setOpen(false), 120)
          }}
          onFocus={() => {
            if (shownOptions.length) setOpen(true)
          }}
        />
        {loading ? (
          <span className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-xs text-ink-muted">
            …
          </span>
        ) : null}
        {open && shownOptions.length > 0 ? (
          <ul
            id={listId}
            role="listbox"
            className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-xl border border-line bg-paper-raised py-1 shadow-soft"
          >
            {shownOptions.map((city) => (
              <li key={`${city.name}-${city.lat}-${city.lon}`}>
                <button
                  type="button"
                  role="option"
                  className="flex w-full flex-col items-start px-3.5 py-2 text-left text-sm hover:bg-accent-soft"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => {
                    onSelect(city)
                    setOpen(false)
                    setOptions([])
                  }}
                >
                  <span className="font-medium text-ink">{city.name}</span>
                  <span className="text-xs text-ink-muted">
                    {[city.admin1, city.country].filter(Boolean).join(', ')}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </Field>
  )
}
