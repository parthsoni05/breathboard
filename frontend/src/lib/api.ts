export const API_URL: string =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? 'http://localhost:8000'

export interface DustDiag {
  valid: boolean
  adc_v: number
  sensor_v: number
  baseline_v: number
  delta_v: number
  delta_pct: number | null
  pm_ug_m3: number | null
  pm_subindex: number | null
}

export interface MqDiag {
  valid: boolean
  adc_v: number
  sensor_v: number
  baseline_v: number
  delta_v: number
  delta_pct: number | null
  rs_kohm: number | null
  rs_ref_kohm: number
  rs_delta_pct: number | null
  sri: number | null
}

export type AqiDriver = 'pm' | 'smoke_gas' | 'co_sensitive'

export interface Reading {
  id: number
  received_at: string
  device_id: string
  sequence: number | null
  simulated: boolean
  samples_valid: boolean
  calibration_version: number
  dust_adc_mv: number
  mq135_adc_mv: number
  mq7_adc_mv: number
  aqi_estimate: number | null
  aqi_category: string | null
  aqi_driver: AqiDriver | null
  pm25_estimate: number | null
  smoke_gas_sri: number | null
  co_sensitive_sri: number | null
  sensors: { gp2y10: DustDiag; mq135: MqDiag; mq7: MqDiag }
}

export interface HistoryPoint {
  t: string
  aqi_estimate: number | null
  pm25_estimate: number | null
  smoke_gas_sri: number | null
  co_sensitive_sri: number | null
  dust_v: number | null
  mq135_v: number | null
  mq7_v: number | null
  mq135_rs_delta_pct: number | null
  mq7_rs_delta_pct: number | null
}

export interface DeviceStatus {
  device_id: string
  last_seen: string | null
  seconds_since: number | null
  online: boolean
  simulated: boolean
  total_readings: number
}

export interface Calibration {
  version: number
  vc: number
  dust_ratio: number
  mq135_ratio: number
  mq7_ratio: number
  mq135_rl_eff_kohm: number
  mq7_rl_eff_kohm: number
  dust_vref: number
  mq135_vref: number
  mq135_rs_ref_kohm: number
  mq7_vref: number
  mq7_rs_ref_kohm: number
  dust_sensitivity_v_per_ug: number
  gas_sri_aqi_scale: number
  pm_breakpoints: [number, number][]
  online_threshold_s: number
  notes: string[]
}

async function get<T>(path: string, params?: Record<string, string | number | undefined>): Promise<T> {
  const url = new URL(API_URL + path)
  for (const [k, v] of Object.entries(params ?? {})) {
    if (v !== undefined && v !== '') url.searchParams.set(k, String(v))
  }
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json() as Promise<T>
}

export const api = {
  latest: (device_id?: string) => get<Reading | null>('/api/readings/latest', { device_id }),
  history: (minutes: number, device_id?: string) =>
    get<HistoryPoint[]>('/api/readings/history', { minutes, device_id }),
  devices: () => get<DeviceStatus[]>('/api/devices'),
  calibration: () => get<Calibration>('/api/calibration'),
}
