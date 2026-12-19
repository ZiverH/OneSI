const pct = (v) => `${Math.round((Number(v) || 0) * 100)}%`

function Row({ label, value, tone = 'neutral', children }) {
  const tones = {
    good: 'text-emerald-700',
    bad: 'text-red-700',
    warn: 'text-amber-700',
    neutral: 'text-slate-700',
  }
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-1.5">
      <span className="text-sm text-slate-500">{label}</span>
      <span className={`text-sm font-medium ${tones[tone]}`}>{value}</span>
      {children && <div className="w-full text-xs text-slate-500">{children}</div>}
    </div>
  )
}

export default function ScoreBreakdown({ scoring }) {
  if (!scoring) return null
  const hits = scoring.rule_hits || {}
  const ruleKw = scoring.rule_code ? hits[scoring.rule_code] || [] : []
  const reasons = scoring.review_reasons || []

  let ruleValue = 'qərar yoxdur'
  let ruleTone = 'neutral'
  if (scoring.rule_code && scoring.rule_agrees) {
    ruleValue = 'Sİ ilə razıdır'
    ruleTone = 'good'
  } else if (scoring.rule_code) {
    ruleValue = `başqa şöbə: ${scoring.rule_name || scoring.rule_code}`
    ruleTone = 'bad'
  }

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/60 px-4 py-2">
      <p className="pt-1 text-xs font-medium uppercase tracking-wide text-slate-400">Əminliyin tərkibi</p>
      <div className="divide-y divide-slate-100">
        {scoring.first_pass && (
          <Row
            label="1-ci mərhələ (sürətli model)"
            value={`${scoring.first_pass.department_code || '—'} · ${pct(scoring.first_pass.confidence)}`}
            tone="warn"
          >
            Şübhəli olduğu üçün güclü model yenidən oxudu
            {scoring.first_pass.review_reasons?.length > 0 && <>: {scoring.first_pass.review_reasons.join('; ')}</>}
          </Row>
        )}
        <Row label={scoring.first_pass ? 'Süni intellekt (2-ci mərhələ)' : 'Süni intellekt'} value={pct(scoring.llm)}>
          {scoring.alt_code && (
            <>
              İkinci variant: {scoring.alt_name || scoring.alt_code} — {pct(scoring.alt)}
            </>
          )}
        </Row>
        <Row label="Açar sözlər" value={ruleValue} tone={ruleTone}>
          {ruleKw.length > 0 && <>Tapıldı: {ruleKw.join(', ')}</>}
        </Row>
        <Row label="Oxunaqlılıq" value={scoring.readable ? 'aydındır' : 'zəifdir'} tone={scoring.readable ? 'good' : 'warn'} />
        <Row
          label="Yekun əminlik"
          value={`${pct(scoring.final)} (hədd ${pct(scoring.threshold)})`}
          tone={reasons.length ? 'warn' : 'good'}
        />
      </div>
      {reasons.length > 0 && (
        <ul className="mb-2 mt-1 space-y-1 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-800">
          {reasons.map((r, i) => (
            <li key={i}>• {r}</li>
          ))}
        </ul>
      )}
    </div>
  )
}
