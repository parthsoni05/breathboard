import { useState } from 'react'
import type { MqDiag, Reading } from '../lib/api'
import { fmt, fmtSigned } from '../lib/format'
import { Badge, Card, SectionTitle, Segmented } from './ui'

type SensorKey = 'gp2y10' | 'mq135' | 'mq7'

const SENSORS: { value: SensorKey; label: string }[] = [
  { value: 'gp2y10', label: 'GP2Y10 · dust' },
  { value: 'mq135', label: 'MQ-135 · smoke & gas' },
  { value: 'mq7', label: 'MQ-7 · CO-sensitive' },
]

const PIN: Record<SensorKey, string> = { gp2y10: 'GPIO34', mq135: 'GPIO35', mq7: 'GPIO32' }

function Row({ label, value, unit, hint }: { label: string; value: string; unit?: string; hint?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-slate-100 py-2.5 last:border-0 dark:border-slate-800">
      <dt className="text-sm text-slate-600 dark:text-slate-400">
        {label}
        {hint && <span className="block text-xs text-slate-400 dark:text-slate-500">{hint}</span>}
      </dt>
      <dd className="tabular font-mono text-sm font-medium">
        {value}
        {unit && <span className="ml-1 text-slate-500">{unit}</span>}
      </dd>
    </div>
  )
}

function deltaTone(v: number | null) {
  if (v === null) return ''
  return v > 0 ? 'text-amber-600 dark:text-amber-400' : v < 0 ? 'text-teal-600 dark:text-teal-400' : ''
}

export function Diagnostics({ reading }: { reading: Reading | null | undefined }) {
  const [sensor, setSensor] = useState<SensorKey>('mq135')

  if (!reading) {
    return (
      <Card>
        <SectionTitle>Sensor diagnostics</SectionTitle>
        <p className="text-sm text-slate-500">Waiting for the first reading…</p>
      </Card>
    )
  }

  const s = reading.sensors[sensor]
  const rawMv = { gp2y10: reading.dust_adc_mv, mq135: reading.mq135_adc_mv, mq7: reading.mq7_adc_mv }[sensor]
  const mq = sensor === 'gp2y10' ? null : (s as MqDiag)
  const hiddenRise = mq && mq.sri === 0 && (mq.rs_delta_pct ?? 0) > 0

  return (
    <Card>
      <SectionTitle right={<Segmented label="Sensor" options={SENSORS} value={sensor} onChange={setSensor} />}>
        Sensor diagnostics
      </SectionTitle>

      <div className="mb-3 flex flex-wrap gap-2">
        <Badge>{PIN[sensor]}</Badge>
        {s.valid ? <Badge tone="green">Reading valid</Badge> : <Badge tone="red">Invalid / saturated</Badge>}
        {!reading.samples_valid && <Badge tone="amber">Device flagged samples</Badge>}
      </div>

      <div className="grid gap-x-10 md:grid-cols-2">
        <dl>
          <h3 className="mb-1 mt-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Voltage</h3>
          <Row label="Raw ADC" value={fmt(rawMv, 1)} unit="mV" />
          <Row label="ADC pin voltage" value={fmt(s.adc_v, 4)} unit="V" />
          <Row label="Sensor voltage" value={fmt(s.sensor_v, 4)} unit="V" hint="ADC × 2 (divider)" />
          <Row label="Baseline voltage" value={fmt(s.baseline_v, 4)} unit="V" />
          <Row label="Change vs base" value={fmtSigned(s.delta_v, 4)} unit="V" />
          <Row label="Change vs base" value={fmtSigned(s.delta_pct, 2)} unit="%" />
        </dl>

        <dl>
          {mq ? (
            <>
              <h3 className="mb-1 mt-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Resistance</h3>
              <Row label="Current Rs" value={fmt(mq.rs_kohm, 3)} unit="kΩ" hint="RL_eff × (Vc / Vout − 1)" />
              <Row label="Reference Rs" value={fmt(mq.rs_ref_kohm, 4)} unit="kΩ" />
              <div className="flex items-baseline justify-between gap-4 border-b border-slate-100 py-2.5 dark:border-slate-800">
                <dt className="text-sm text-slate-600 dark:text-slate-400">Rs change vs ref</dt>
                <dd className={`tabular font-mono text-sm font-semibold ${deltaTone(mq.rs_delta_pct)}`}>
                  {fmtSigned(mq.rs_delta_pct, 1)}
                  <span className="ml-1 text-slate-500">%</span>
                </dd>
              </div>
              <Row label="SRI" value={fmt(mq.sri, 1)} unit="/ 100" hint="clamp(100 × (1 − Rs/Rs_ref), 0, 100)" />
            </>
          ) : (
            <>
              <h3 className="mb-1 mt-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Dust estimate</h3>
              <Row
                label="PM2.5 Estimate"
                value={fmt(reading.sensors.gp2y10.pm_ug_m3, 2)}
                unit="µg/m³"
                hint="max(0, (Vo − Vref) / 0.005)"
              />
              <Row label="PM sub-index" value={fmt(reading.sensors.gp2y10.pm_subindex, 2)} />
            </>
          )}
        </dl>
      </div>

      {hiddenRise && (
        <p className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
          SRI shows 0 because Rs is <strong>{fmt(mq!.rs_delta_pct, 1)}% above</strong> its reference — the sensor moved
          in the opposite direction to a gas response. Common causes: warm-up, humidity/temperature change, supply
          voltage, or baseline drift since calibration.
        </p>
      )}
    </Card>
  )
}
