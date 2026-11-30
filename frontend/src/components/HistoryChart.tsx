import { useState } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api, type HistoryPoint } from '../lib/api'
import { AQI_BANDS, clockTime } from '../lib/format'
import { useTheme } from '../lib/useTheme'
import { usePoll } from '../lib/usePoll'
import { Card, SectionTitle, Segmented } from './ui'

const WINDOWS = [
  { value: 15, label: '15 min' },
  { value: 60, label: '1 h' },
  { value: 360, label: '6 h' },
  { value: 1440, label: '24 h' },
  { value: 10080, label: '7 d' },
]

type MetricKey = 'aqi' | 'pm' | 'sri' | 'volts' | 'rs'

interface Series {
  key: keyof HistoryPoint
  name: string
  color: string
}

const METRICS: Record<MetricKey, { label: string; unit: string; series: Series[]; digits: number; zeroLine?: boolean }> = {
  aqi: { label: 'AQI estimate', unit: '/500', digits: 0, series: [{ key: 'aqi_estimate', name: 'CPCB-Based AQI Estimate', color: '#0d9488' }] },
  pm: { label: 'PM2.5', unit: 'µg/m³', digits: 1, series: [{ key: 'pm25_estimate', name: 'PM2.5 Estimate', color: '#6366f1' }] },
  sri: {
    label: 'SRIs',
    unit: '/100',
    digits: 1,
    series: [
      { key: 'smoke_gas_sri', name: 'Smoke & Gas SRI', color: '#f59e0b' },
      { key: 'co_sensitive_sri', name: 'CO-Sensitive SRI', color: '#e11d48' },
    ],
  },
  volts: {
    label: 'Sensor voltages',
    unit: 'V',
    digits: 3,
    series: [
      { key: 'dust_v', name: 'GP2Y10', color: '#6366f1' },
      { key: 'mq135_v', name: 'MQ-135', color: '#f59e0b' },
      { key: 'mq7_v', name: 'MQ-7', color: '#e11d48' },
    ],
  },
  rs: {
    label: 'Rs change',
    unit: '%',
    digits: 1,
    zeroLine: true,
    series: [
      { key: 'mq135_rs_delta_pct', name: 'MQ-135 Rs vs ref', color: '#f59e0b' },
      { key: 'mq7_rs_delta_pct', name: 'MQ-7 Rs vs ref', color: '#e11d48' },
    ],
  },
}

export function HistoryChart({ deviceId, refreshMs }: { deviceId: string | undefined; refreshMs: number }) {
  const [minutes, setMinutes] = useState(60)
  const [metric, setMetric] = useState<MetricKey>('aqi')
  const { dark } = useTheme()
  const { data, error } = usePoll(() => api.history(minutes, deviceId), refreshMs, [minutes, deviceId])

  const m = METRICS[metric]
  const axis = dark ? '#94a3b8' : '#64748b'
  const grid = dark ? '#1e293b' : '#e2e8f0'
  const longWindow = minutes > 1440 / 2

  return (
    <Card>
      <SectionTitle
        right={
          <Segmented label="Time window" options={WINDOWS} value={minutes} onChange={setMinutes} />
        }
      >
        History
      </SectionTitle>

      <div className="mb-4">
        <Segmented
          label="Metric"
          options={(Object.keys(METRICS) as MetricKey[]).map((k) => ({ value: k, label: METRICS[k].label }))}
          value={metric}
          onChange={setMetric}
        />
      </div>

      <div className="h-80">
        {error ? (
          <Empty>Could not load history ({error.message}).</Empty>
        ) : data && data.length === 0 ? (
          <Empty>No readings in this window.</Empty>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data ?? []} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
              <CartesianGrid stroke={grid} vertical={false} />
              <XAxis
                dataKey="t"
                tickFormatter={(t: string) => tickTime(t, longWindow)}
                stroke={axis}
                fontSize={12}
                minTickGap={40}
              />
              <YAxis
                stroke={axis}
                fontSize={12}
                width={56}
                domain={metric === 'aqi' ? [0, (max: number) => Math.max(100, Math.ceil(max / 50) * 50)] : ['auto', 'auto']}
                tickFormatter={(v: number) => v.toFixed(m.digits > 2 ? 2 : m.digits === 0 ? 0 : 1)}
              />
              <Tooltip
                labelFormatter={(t) => clockTime(String(t), true)}
                formatter={(v) => (typeof v === 'number' ? `${v.toFixed(m.digits)} ${m.unit}` : '—')}
                contentStyle={{
                  background: dark ? '#0f172a' : '#fff',
                  border: `1px solid ${grid}`,
                  borderRadius: 8,
                  fontSize: 13,
                }}
              />
              {m.series.length > 1 && <Legend wrapperStyle={{ fontSize: 13 }} />}
              {m.zeroLine && <ReferenceLine y={0} stroke={axis} strokeDasharray="4 4" />}
              {metric === 'aqi' &&
                AQI_BANDS.slice(0, -1).map((b) => (
                  <ReferenceLine key={b.name} y={b.max} stroke={b.color} strokeOpacity={0.5} strokeDasharray="3 5" />
                ))}
              {m.series.map((s) => (
                <Line
                  key={s.key}
                  type="monotone"
                  dataKey={s.key}
                  name={s.name}
                  stroke={s.color}
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                  connectNulls
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
      {metric === 'rs' && (
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
          Positive = sensing resistance above its calibration reference (SRI clamps to 0). Negative = resistance fell,
          which is what raises the SRI.
        </p>
      )}
    </Card>
  )
}

function tickTime(iso: string, withDate: boolean): string {
  const d = new Date(iso)
  return withDate
    ? d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit' })
    : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-slate-300 text-sm text-slate-500 dark:border-slate-700">
      {children}
    </div>
  )
}
