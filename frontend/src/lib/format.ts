export function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—'
  return v.toFixed(digits)
}

export function fmtSigned(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—'
  return (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(digits)
}

export function ago(iso: string | null | undefined, now: number): string {
  if (!iso) return 'never'
  const s = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000))
  if (s < 60) return `${s} s ago`
  const m = Math.round(s / 60)
  if (m < 60) return `${m} min ago`
  const h = Math.round(m / 60)
  if (h < 48) return `${h} h ago`
  return `${Math.round(h / 24)} d ago`
}

export function clockTime(iso: string, withDate = false): string {
  const d = new Date(iso)
  return withDate
    ? d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
    : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

/** CPCB category bands and colours (used for the custom estimate's labels only). */
export const AQI_BANDS = [
  { max: 50, name: 'Good', color: '#16a34a' },
  { max: 100, name: 'Satisfactory', color: '#84cc16' },
  { max: 200, name: 'Moderate', color: '#eab308' },
  { max: 300, name: 'Poor', color: '#f97316' },
  { max: 400, name: 'Very Poor', color: '#dc2626' },
  { max: 500, name: 'Severe', color: '#7f1d1d' },
] as const

export function aqiBand(score: number | null | undefined) {
  if (score === null || score === undefined) return undefined
  return AQI_BANDS.find((b) => score <= b.max) ?? AQI_BANDS[AQI_BANDS.length - 1]
}

export const DRIVER_LABEL: Record<string, string> = {
  pm: 'PM2.5 Estimate',
  smoke_gas: 'Smoke & Gas SRI',
  co_sensitive: 'CO-Sensitive SRI',
}
