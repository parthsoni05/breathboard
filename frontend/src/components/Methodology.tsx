import type { Calibration } from '../lib/api'
import { Card, SectionTitle } from './ui'

function Formula({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="text-sm font-semibold">{title}</h3>
      <pre className="mt-1.5 overflow-x-auto rounded-lg bg-slate-100 px-3 py-2 font-mono text-[13px] leading-relaxed dark:bg-slate-800">
        {children}
      </pre>
    </div>
  )
}

export function Methodology({ cal }: { cal: Calibration | undefined }) {
  if (!cal) return null
  const bps = cal.pm_breakpoints.map(([c, i]) => `${c}→${i}`).join(', ')

  return (
    <Card>
      <SectionTitle>How the numbers are calculated</SectionTitle>
      <div className="grid gap-5 lg:grid-cols-2">
        <Formula title="Sensor voltage (all sensors)">
          {`V_sensor = V_adc_pin × 2        (equal-resistor divider)`}
        </Formula>
        <Formula title="PM2.5 Estimate (GP2Y10)">
          {`PM = max(0, (V_dust − ${cal.dust_vref}) / ${cal.dust_sensitivity_v_per_ug})   µg/m³`}
        </Formula>
        <Formula title="Sensing resistance (MQ-135, MQ-7)">
          {`Rs = RL_eff × (${cal.vc} / V_sensor − 1)\nRL_eff: MQ-135 ${cal.mq135_rl_eff_kohm} kΩ · MQ-7 ${cal.mq7_rl_eff_kohm} kΩ`}
        </Formula>
        <Formula title="Sensor Response Index">
          {`SRI = clamp(100 × (1 − Rs / Rs_ref), 0, 100)\nRs_ref: MQ-135 ${cal.mq135_rs_ref_kohm} kΩ · MQ-7 ${cal.mq7_rs_ref_kohm} kΩ`}
        </Formula>
        <Formula title="PM sub-index (piecewise linear, µg/m³ → index)">{bps}</Formula>
        <Formula title="CPCB-Based AQI Estimate">
          {`AQI = clamp(max(PM_subindex, ${cal.gas_sri_aqi_scale}×SRI_135, ${cal.gas_sri_aqi_scale}×SRI_7), 0, 500)`}
        </Formula>
      </div>

      <h3 className="mt-6 text-sm font-semibold">Limitations</h3>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-600 dark:text-slate-400">
        {cal.notes.map((n) => (
          <li key={n}>{n}</li>
        ))}
      </ul>
      <p className="mt-4 text-xs text-slate-500">Calibration version {cal.version}</p>
    </Card>
  )
}
