import { defineStore } from 'pinia'
import { ref } from 'vue'
import { apiRequest } from '@/services/api'

export interface QueuedGateEvent {
  client_event_id: string
  qr_payload: string
  event_type: 'TIME_IN' | 'TIME_OUT' | 'TEMP_OUT' | 'RE_ENTRY'
  device_timestamp: string
}

const STORAGE_KEY = 'k12_offline_gate_queue_v1'

export const useOfflineQueueStore = defineStore('offlineQueue', () => {
  const queue = ref<QueuedGateEvent[]>(loadQueue())
  const syncing = ref(false)

  function loadQueue(): QueuedGateEvent[] {
    try {
      const raw = localStorage.getItem(STORAGE_KEY)
      return raw ? (JSON.parse(raw) as QueuedGateEvent[]) : []
    } catch {
      return []
    }
  }

  function persist(): void {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(queue.value))
  }

  function enqueue(
    qrPayload: string,
    eventType: QueuedGateEvent['event_type']
  ): QueuedGateEvent {
    const item: QueuedGateEvent = {
      client_event_id: crypto.randomUUID(),
      qr_payload: qrPayload,
      event_type: eventType,
      device_timestamp: new Date().toISOString(),
    }
    queue.value.push(item)
    persist()
    return item
  }

  async function syncAll(): Promise<{ synced: number; conflicts: number }> {
    if (queue.value.length === 0 || syncing.value) {
      return { synced: 0, conflicts: 0 }
    }
    syncing.value = true
    try {
      const results = await apiRequest<Array<{ client_event_id: string; status: string }>>(
        '/gate-attendance/sync',
        {
          method: 'POST',
          body: JSON.stringify({ events: queue.value }),
        }
      )
      const synced = results.filter((r) => r.status === 'SYNCED').length
      const conflicts = results.filter((r) => r.status === 'CONFLICT').length
      queue.value = []
      persist()
      return { synced, conflicts }
    } finally {
      syncing.value = false
    }
  }

  return { queue, syncing, enqueue, syncAll }
})

