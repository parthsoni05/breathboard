import type { DeviceStatus } from '../lib/api'
import { ago } from '../lib/format'
import { useNow } from '../lib/usePoll'
import { Badge } from './ui'

interface Props {
  devices: DeviceStatus[] | undefined
  selected: string | undefined
  onSelect: (id: string) => void
  apiError: Error | undefined
  onlineThresholdMs: number
}

export function StatusBar({ devices, selected, onSelect, apiError, onlineThresholdMs }: Props) {
  const now = useNow()
  const current = devices?.find((d) => d.device_id === selected) ?? devices?.[0]
  // Recompute "online" locally so the badge flips without waiting for the next poll.
  const online = current?.last_seen
    ? now - new Date(current.last_seen).getTime() <= onlineThresholdMs
    : false

  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      {apiError ? (
        <Badge tone="red">API unreachable</Badge>
      ) : current ? (
        <Badge tone={online ? 'green' : 'red'}>
          <span className={`size-2 rounded-full ${online ? 'animate-pulse bg-emerald-500' : 'bg-red-500'}`} />
          {online ? 'Online' : 'Offline'}
        </Badge>
      ) : (
        <Badge>No device yet</Badge>
      )}

      {current?.simulated && <Badge tone="violet">Simulated data</Badge>}

      {current && (
        <span className="text-slate-500 dark:text-slate-400">
          Last upload {ago(current.last_seen, now)} · {current.total_readings.toLocaleString()} readings
        </span>
      )}

      {devices && devices.length > 1 && (
        <label className="ml-auto flex items-center gap-2 text-slate-500 dark:text-slate-400">
          Device
          <select
            value={current?.device_id}
            onChange={(e) => onSelect(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          >
            {devices.map((d) => (
              <option key={d.device_id} value={d.device_id}>
                {d.device_id}
                {d.simulated ? ' (simulated)' : ''}
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  )
}
