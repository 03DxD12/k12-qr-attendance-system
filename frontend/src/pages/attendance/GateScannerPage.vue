<script setup lang="ts">
import { RefreshCw, UserCheck } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import QrScannerWidget from '@/components/QrScannerWidget.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'
import { useOfflineQueueStore } from '@/stores/offlineQueue'

type GateMode = 'TIME_IN' | 'TIME_OUT' | 'TEMP_OUT' | 'RE_ENTRY'

interface ScanResult {
  student_id: number
  student_number: string
  full_name: string
  grade_level?: string
  section?: string
  has_photo: boolean
  event_type: string
  server_timestamp: string
  calculated_status: string
}

const mode = ref<GateMode>('TIME_IN')
const offlineStore = useOfflineQueueStore()
const lastResult = ref<ScanResult | null>(null)
const scanError = ref<string | null>(null)
const syncMsg = ref<string | null>(null)

const todayData = ref<{
  date: string
  stats: {
    total_students: number
    present: number
    late: number
    absent: number
    incomplete: number
  }
  recent_events: Array<{
    id: number
    student_number: string
    full_name: string
    event_type: string
    server_timestamp: string
  }>
} | null>(null)

const manualStudentNo = ref('')
const manualReason = ref('')

async function loadToday() {
  try {
    todayData.value = await apiRequest('/gate-attendance/today')
  } catch {
    // offline
  }
}

onMounted(loadToday)

async function handleScan(payload: string) {
  scanError.value = null
  syncMsg.value = null
  if (!navigator.onLine) {
    offlineStore.enqueue(payload, mode.value)
    syncMsg.value = `Offline: queued ${mode.value} scan locally (${offlineStore.queue.length} pending)`
    return
  }
  try {
    lastResult.value = await apiRequest<ScanResult>('/gate-attendance/scan', {
      method: 'POST',
      body: JSON.stringify({ qr_payload: payload, event_type: mode.value }),
    })
    await loadToday()
  } catch (e) {
    scanError.value = e instanceof Error ? e.message : 'Scan rejected'
  }
}

async function submitManual() {
  scanError.value = null
  try {
    lastResult.value = await apiRequest<ScanResult>('/gate-attendance/manual', {
      method: 'POST',
      body: JSON.stringify({
        student_number: manualStudentNo.value,
        event_type: mode.value,
        reason: manualReason.value,
      }),
    })
    manualStudentNo.value = ''
    manualReason.value = ''
    await loadToday()
  } catch (e) {
    scanError.value = e instanceof Error ? e.message : 'Manual entry failed'
  }
}

async function syncOffline() {
  const res = await offlineStore.syncAll()
  syncMsg.value = `Synced ${res.synced} event(s), ${res.conflicts} conflict(s).`
  await loadToday()
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-slate-900">School Gate QR Scanner</h1>
          <p class="text-sm text-slate-500">Official school entrance & exit attendance</p>
        </div>

        <button
          v-if="offlineStore.queue.length > 0"
          type="button"
          class="inline-flex items-center gap-2 rounded-lg bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700"
          @click="syncOffline"
        >
          <RefreshCw class="h-3.5 w-3.5" />
          Sync {{ offlineStore.queue.length }} Offline Event(s)
        </button>
      </div>

      <!-- Mode Selector -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <button
          v-for="m in (['TIME_IN', 'TIME_OUT', 'TEMP_OUT', 'RE_ENTRY'] as GateMode[])"
          :key="m"
          type="button"
          class="rounded-xl border px-4 py-3 text-sm font-semibold transition-all"
          :class="
            mode === m
              ? m === 'TIME_IN' || m === 'RE_ENTRY'
                ? 'bg-emerald-600 text-white border-emerald-600 shadow-sm'
                : 'bg-sky-600 text-white border-sky-600 shadow-sm'
              : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
          "
          @click="mode = m"
        >
          {{ m.replace('_', ' ') }}
        </button>
      </div>

      <div v-if="todayData" class="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div class="bg-white rounded-xl border border-slate-200 p-3.5">
          <p class="text-xs text-slate-500">Present</p>
          <p class="text-xl font-bold text-emerald-600">{{ todayData.stats.present }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-3.5">
          <p class="text-xs text-slate-500">Late</p>
          <p class="text-xl font-bold text-amber-600">{{ todayData.stats.late }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-3.5">
          <p class="text-xs text-slate-500">Not Yet Recorded</p>
          <p class="text-xl font-bold text-slate-700">{{ todayData.stats.absent }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-3.5">
          <p class="text-xs text-slate-500">Incomplete</p>
          <p class="text-xl font-bold text-rose-600">{{ todayData.stats.incomplete }}</p>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <div class="flex items-center justify-between">
            <h2 class="text-base font-semibold text-slate-900">Active Mode: {{ mode.replace('_', ' ') }}</h2>
          </div>
          <QrScannerWidget @scan="handleScan" />

          <p v-if="scanError" class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-sm text-rose-700">
            {{ scanError }}
          </p>
          <p v-if="syncMsg" class="rounded-lg bg-amber-50 border border-amber-200 p-3 text-sm text-amber-800">
            {{ syncMsg }}
          </p>
        </div>

        <div class="space-y-6">
          <!-- Verification Result Card -->
          <div class="bg-white rounded-xl border border-slate-200 p-5">
            <h2 class="text-base font-semibold text-slate-900 mb-3">Student Identity Verification</h2>
            <div v-if="lastResult" class="flex items-start gap-4">
              <div class="h-20 w-20 rounded-xl bg-slate-100 border border-slate-200 overflow-hidden flex items-center justify-center shrink-0">
                <img
                  v-if="lastResult.has_photo"
                  :src="`/api/v1/school/students/${lastResult.student_id}/photo`"
                  alt="Student photo"
                  class="h-full w-full object-cover"
                />
                <UserCheck v-else class="h-8 w-8 text-slate-400" />
              </div>
              <div class="space-y-1">
                <p class="text-lg font-bold text-slate-900">{{ lastResult.full_name }}</p>
                <p class="text-xs font-mono text-slate-500">ID: {{ lastResult.student_number }}</p>
                <p class="text-xs text-slate-600">{{ lastResult.grade_level }} {{ lastResult.section }}</p>
                <div class="pt-1 flex items-center gap-2">
                  <StatusBadge :status="lastResult.calculated_status" />
                  <span class="text-xs text-slate-500">{{ lastResult.event_type }}</span>
                </div>
              </div>
            </div>
            <p v-else class="text-sm text-slate-500">Scan a student QR code to verify identity and record attendance.</p>
          </div>

          <!-- Authorized Manual Attendance Fallback -->
          <form class="bg-white rounded-xl border border-slate-200 p-5 space-y-3" @submit.prevent="submitManual">
            <h2 class="text-sm font-semibold text-slate-900">Authorized Manual Attendance</h2>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <input
                v-model="manualStudentNo"
                placeholder="Student Number"
                required
                class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                v-model="manualReason"
                placeholder="Reason (e.g. Forgot QR ID)"
                required
                minlength="3"
                class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <button type="submit" class="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white">
              Record Manual {{ mode.replace('_', ' ') }}
            </button>
          </form>
        </div>
      </div>

      <div v-if="todayData" class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="px-5 py-3 border-b border-slate-200">
          <h2 class="text-sm font-semibold text-slate-900">Recent Gate Scans</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-xs">
            <thead class="bg-slate-50 text-left font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-2.5">Student</th>
                <th class="px-4 py-2.5">Number</th>
                <th class="px-4 py-2.5">Event</th>
                <th class="px-4 py-2.5">Timestamp</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="e in todayData.recent_events" :key="e.id">
                <td class="px-4 py-2.5 font-medium text-slate-900">{{ e.full_name }}</td>
                <td class="px-4 py-2.5 font-mono">{{ e.student_number }}</td>
                <td class="px-4 py-2.5"><StatusBadge :status="e.event_type" /></td>
                <td class="px-4 py-2.5 font-mono">{{ e.server_timestamp }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

