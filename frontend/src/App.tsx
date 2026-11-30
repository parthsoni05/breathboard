import { useState } from 'react'
import { Diagnostics } from './components/Diagnostics'
import { HeadlineCards } from './components/HeadlineCards'
import { HistoryChart } from './components/HistoryChart'
import { Methodology } from './components/Methodology'
import { StatusBar } from './components/StatusBar'
import { ThemeToggle } from './components/ThemeToggle'
import { api } from './lib/api'
import { clockTime } from './lib/format'
import { useNow, usePoll } from './lib/usePoll'

const REFRESH_MS = 5000

export default function App() {
  const [deviceId, setDeviceId] = useState<string>()
  const now = useNow()

  const devices = usePoll(api.devices, REFRESH_MS)
  const latest = usePoll(() => api.latest(deviceId), REFRESH_MS, [deviceId])
  const cal = usePoll(api.calibration, 0)

  const reading = latest.data
  const activeDevice = deviceId ?? reading?.device_id
  const threshold = (cal.data?.online_threshold_s ?? 60) * 1000
  const stale = !!reading && now - new Date(reading.received_at).getTime() > threshold

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="mb-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">BreathBoard</h1>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Low-cost ESP32 air-quality monitor · GP2Y10 optical dust sensor, MQ-135 and MQ-7 gas sensors
            </p>
          </div>
          <ThemeToggle />
        </div>
        <div className="mt-4">
          <StatusBar devices={devices.data} selected={activeDevice} onSelect={setDeviceId}
            apiError={devices.error}
            onlineThresholdMs={threshold}
          />
        </div>
      </header>

      {stale && (
        <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
          Showing the last reading received at {clockTime(reading!.received_at, true)} — the device is not uploading.
        </div>
      )}

      <main className="space-y-6">
        <HeadlineCards reading={reading} stale={stale} />
        <HistoryChart deviceId={activeDevice} refreshMs={REFRESH_MS} />
        <Diagnostics reading={reading} />
        <Methodology cal={cal.data} />
      </main>

      <footer className="mt-10 text-center text-xs text-slate-400">
        Experimental estimates from uncalibrated low-cost sensors — not for health or safety decisions.
      </footer>
    </div>
  )
}
