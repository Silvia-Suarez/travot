import { budgetCategoryLabel, formatMoney } from '../../lib/format'
import type { Budget } from '../../lib/schemas'

type BudgetBarProps = {
  budget: Budget
}

export function BudgetBar({ budget }: BudgetBarProps) {
  const usedPct = Math.min(100, Math.round(budget.usage_ratio * 100))

  return (
    <section className="space-y-4 rounded-2xl border border-line bg-paper-raised p-4 shadow-soft sm:p-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-bold">Presupuesto</h2>
          <p className="text-sm text-ink-muted">
            Total {formatMoney(budget.total, budget.currency)} de{' '}
            {formatMoney(budget.budget_total, budget.currency)}
          </p>
        </div>
        <p
          className={[
            'text-sm font-semibold',
            budget.over_budget ? 'text-danger' : 'text-accent-deep',
          ].join(' ')}
        >
          {budget.over_budget
            ? `Excede ${formatMoney(Math.abs(budget.difference), budget.currency)}`
            : `Quedan ${formatMoney(budget.difference, budget.currency)}`}
        </p>
      </div>

      <div
        className="h-2.5 overflow-hidden rounded-full bg-line"
        role="progressbar"
        aria-valuenow={usedPct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Uso del presupuesto"
      >
        <div
          className={[
            'h-full rounded-full transition-all duration-500',
            budget.over_budget ? 'bg-danger' : 'bg-accent',
          ].join(' ')}
          style={{ width: `${usedPct}%` }}
        />
      </div>

      <ul className="grid gap-2 sm:grid-cols-2">
        {budget.lines.map((line) => (
          <li
            key={line.category}
            className="flex items-center justify-between gap-3 text-sm"
          >
            <span className="text-ink-muted">
              {budgetCategoryLabel(line.category)}
              {line.is_estimate ? ' · estimado' : ''}
            </span>
            <span className="font-medium text-ink">
              {formatMoney(line.amount, budget.currency)}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
