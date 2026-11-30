import type { Reading } from '../lib/api'
import { AQI_BANDS, DRIVER_LABEL, aqiBand, fmt } from '../lib/format'

function SriBar({ value }: { value: number | null }) {
  const pct = value === null ? 0 : Math.max(0, Math.min(100, value))
  return (
    <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
      <div className="h-full rounded-full bg-teal-500 transition-[width] duration-700" style={{ width: `${pct}%` }} />
    </div>
  )
}

function Tile({ index, title, children, foot }: { index: number; title: string; children: React.ReactNode; foot: string }) {
  return (
    <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
        {index}. {title}
      </div>
      <div className="mt-2 flex-1">{children}</div>
      <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">{foot}</p>
    </div>
  )
}

export function HeadlineCards({ reading, stale }: { reading: Reading | null | undefined; stale: boolean }) {
  const band = aqiBand(reading?.aqi_estimate)
  const aqiPos = reading?.aqi_estimate != null ? (reading.aqi_estimate / 500) * 100 : null

  return (
    <div className={`grid gap-4 sm:grid-cols-2 xl:grid-cols-4 ${stale ? 'opacity-60' : ''}`}>
      <Tile index={1} title="CPCB-Based AQI Estimate" foot="Custom CPCB-inspired score · not an official AQI">
        <div className="flex items-baseline gap-2">
          <span className="tabular text-5xl font-bold tracking-tight" style={{ color: band?.color }}>
            {reading?.aqi_estimate != null ? Math.round(reading.aqi_estimate) : '—'}
          </span>
          <span className="text-slate-500 dark:text-slate-400">/ 500</span>
        </div>
        <div className="mt-1 text-sm font-medium">
          {band?.name ?? '—'}
          {reading?.aqi_driver && (
            <span className="font-normal text-slate-500 dark:text-slate-400"> · driven by {DRIVER_LABEL[reading.aqi_driver]}</span>
          )}
        </div>
        <div className="relative mt-4">
          <div className="flex h-2 overflow-hidden rounded-full">
            {AQI_BANDS.map((b, i) => (
              <div
                key={b.name}
                title={b.name}
                style={{ background: b.color, flexGrow: b.max - (i ? AQI_BANDS[i - 1].max : 0) }}
              />
            ))}
          </div>
          {aqiPos !== null && (
            <div
              className="absolute -top-1 h-4 w-1 -translate-x-1/2 rounded-full bg-slate-900 ring-2 ring-white transition-[left] duration-700 dark:bg-white dark:ring-slate-900"
              style={{ left: `${aqiPos}%` }}
            />
          )}
        </div>
      </Tile>

      <Tile index={2} title="PM2.5 Estimate" foot="GP2Y10 optical dust proxy · not size-selective PM2.5">
        <div className="flex items-baseline gap-2">
          <span className="tabular text-5xl font-bold tracking-tight">{fmt(reading?.pm25_estimate, 1)}</span>
          <span className="text-slate-500 dark:text-slate-400">µg/m³</span>
        </div>
        <div className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          PM sub-index {fmt(reading?.sensors.gp2y10.pm_subindex, 0)}
        </div>
      </Tile>

      <Tile index={3} title="Smoke & Gas SRI" foot="MQ-135 relative response vs. room-air baseline">
        <div className="flex items-baseline gap-2">
          <span className="tabular text-5xl font-bold tracking-tight">{fmt(reading?.smoke_gas_sri, 1)}</span>
          <span className="text-slate-500 dark:text-slate-400">/ 100</span>
        </div>
        <SriBar value={reading?.smoke_gas_sri ?? null} />
      </Tile>

      <Tile index={4} title="CO-Sensitive SRI" foot="MQ-7 relative response · not CO ppm, not a CO alarm">
        <div className="flex items-baseline gap-2">
          <span className="tabular text-5xl font-bold tracking-tight">{fmt(reading?.co_sensitive_sri, 1)}</span>
          <span className="text-slate-500 dark:text-slate-400">/ 100</span>
        </div>
        <SriBar value={reading?.co_sensitive_sri ?? null} />
      </Tile>
    </div>
  )
}
