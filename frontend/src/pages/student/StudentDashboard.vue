<script setup lang="ts">
import { Download, Printer } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

const qrMeta = ref<{
  student_id: number
  student_number: string
  full_name: string
  grade_level?: string
  section?: string
  qr_status?: string
} | null>(null)

const dash = ref<{
  today: { status: string; time_in?: string; time_out?: string }
  attendance_percentage: number
  daily_history: Array<{ id: number; date: string; status: string; time_in?: string; time_out?: string }>
  classroom_history: Array<{ id: number; date: string; subject_name: string; section_name: string; status: string }>
} | null>(null)

const activeHistoryTab = ref<'daily' | 'classroom'>('daily')
const corrForm = ref({ target_record_id: 0, requested_status: 'EXCUSED', reason: '' })
const msg = ref<string | null>(null)
const err = ref<string | null>(null)
const qrImageUrl = '/api/v1/qr/my-qr/image'

onMounted(async () => {
  try {
    const [q, d] = await Promise.all([
      apiRequest<typeof qrMeta.value>('/qr/my-qr'),
      apiRequest<typeof dash.value>('/reports/dashboard/student'),
    ])
    qrMeta.value = q
    dash.value = d
  } catch (e) {
    err.value = e instanceof Error ? e.message : 'Unable to load student portal'
  }
})

function printId() {
  window.print()
}

async function requestReplacement() {
  err.value = null
  try {
    await apiRequest('/qr/my-qr/request-replacement', {
      method: 'POST',
      body: JSON.stringify({ reason: 'Student requested QR replacement' }),
    })
    msg.value = 'QR replacement request submitted to school administration.'
  } catch (e) {
    err.value = e instanceof Error ? e.message : 'Request failed'
  }
}

async function submitCorrection() {
  if (!corrForm.value.target_record_id) return
  err.value = null
  try {
    await apiRequest('/corrections/', {
      method: 'POST',
      body: JSON.stringify({
        target_type: 'DAILY_SUMMARY',
        target_record_id: corrForm.value.target_record_id,
        requested_status: corrForm.value.requested_status,
        reason: corrForm.value.reason,
      }),
    })
    msg.value = 'Attendance correction request submitted for review.'
    corrForm.value.reason = ''
  } catch (e) {
    err.value = e instanceof Error ? e.message : 'Failed to submit correction request'
  }
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900">Student Portal &amp; Digital ID</h1>
        <p class="text-sm text-slate-500 mt-1">
          Personal QR credential, daily school gate attendance, and subject attendance records
        </p>
      </div>

      <p v-if="msg" role="status" class="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-700">
        {{ msg }}
      </p>
      <p v-if="err" role="alert" class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-sm text-rose-700">
        {{ err }}
      </p>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <!-- Digital Student ID & QR -->
        <div
          v-if="qrMeta"
          class="lg:col-span-4 bg-white rounded-2xl border border-slate-200 p-6 flex flex-col items-center text-center space-y-4"
        >
          <div>
            <p class="text-xs font-semibold uppercase tracking-wider text-indigo-600">Digital Student ID</p>
            <h2 class="text-lg font-bold text-slate-900 mt-1">{{ qrMeta.full_name }}</h2>
            <p class="text-xs font-mono text-slate-500 tabular-nums">{{ qrMeta.student_number }}</p>
            <p class="text-xs text-slate-600 mt-0.5">{{ qrMeta.grade_level }} {{ qrMeta.section }}</p>
          </div>

          <img
            v-if="qrMeta.qr_status === 'ACTIVE'"
            :src="qrImageUrl"
            alt="Student QR Code"
            class="w-48 h-48 rounded-xl border border-slate-200 p-2 bg-white"
          />
          <StatusBadge v-if="qrMeta.qr_status" :status="qrMeta.qr_status" />

          <div class="flex flex-wrap justify-center gap-2 pt-2">
            <a
              :href="qrImageUrl"
              download="student-qr.png"
              class="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Download class="h-3.5 w-3.5" /> Download QR
            </a>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              @click="printId"
            >
              <Printer class="h-3.5 w-3.5" /> Print ID
            </button>
          </div>
          <button
            type="button"
            class="text-xs text-slate-500 hover:text-indigo-600 underline underline-offset-2"
            @click="requestReplacement"
          >
            Request QR Replacement
          </button>
        </div>

        <!-- Today's Summary & History -->
        <div v-if="dash" class="lg:col-span-8 space-y-6">
          <div class="bg-white rounded-xl border border-slate-200 grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-slate-200">
            <div class="p-4">
              <p class="text-xs font-medium text-slate-500">Today's Gate Status</p>
              <div class="mt-2"><StatusBadge :status="dash.today.status" /></div>
            </div>
            <div class="p-4">
              <p class="text-xs font-medium text-slate-500">Time-In / Time-Out</p>
              <p class="mt-1.5 text-xs font-mono text-slate-800 tabular-nums">
                In: {{ dash.today.time_in || '-' }}<br />
                Out: {{ dash.today.time_out || '-' }}
              </p>
            </div>
            <div class="p-4">
              <p class="text-xs font-medium text-slate-500">Attendance Percentage</p>
              <p class="mt-1 text-2xl font-bold text-indigo-600 tabular-nums">{{ dash.attendance_percentage }}%</p>
            </div>
          </div>

          <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
            <div class="px-5 py-3 border-b border-slate-200 flex items-center justify-between gap-2">
              <div class="flex gap-1 rounded-lg bg-slate-100 p-1">
                <button
                  type="button"
                  class="rounded-md px-3 py-1.5 text-xs font-semibold transition-colors"
                  :class="activeHistoryTab === 'daily' ? 'bg-white text-slate-900 border border-slate-200' : 'text-slate-600'"
                  @click="activeHistoryTab = 'daily'"
                >
                  Daily Gate Attendance
                </button>
                <button
                  type="button"
                  class="rounded-md px-3 py-1.5 text-xs font-semibold transition-colors"
                  :class="activeHistoryTab === 'classroom' ? 'bg-white text-slate-900 border border-slate-200' : 'text-slate-600'"
                  @click="activeHistoryTab = 'classroom'"
                >
                  Classroom Subjects
                </button>
              </div>
            </div>

            <div v-if="activeHistoryTab === 'daily'" class="overflow-x-auto">
              <table class="min-w-full divide-y divide-slate-200 text-xs">
                <thead class="bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th class="px-4 py-2.5">Date</th>
                    <th class="px-4 py-2.5">Time-In</th>
                    <th class="px-4 py-2.5">Time-Out</th>
                    <th class="px-4 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 tabular-nums">
                  <tr v-if="dash.daily_history.length === 0">
                    <td colspan="4" class="px-4 py-6 text-center text-slate-500">No daily attendance records yet.</td>
                  </tr>
                  <tr v-for="h in dash.daily_history" :key="h.id">
                    <td class="px-4 py-2.5 font-mono">{{ h.date }}</td>
                    <td class="px-4 py-2.5 font-mono">{{ h.time_in || '-' }}</td>
                    <td class="px-4 py-2.5 font-mono">{{ h.time_out || '-' }}</td>
                    <td class="px-4 py-2.5"><StatusBadge :status="h.status" /></td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div v-else class="overflow-x-auto">
              <table class="min-w-full divide-y divide-slate-200 text-xs">
                <thead class="bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th class="px-4 py-2.5">Date</th>
                    <th class="px-4 py-2.5">Subject</th>
                    <th class="px-4 py-2.5">Section</th>
                    <th class="px-4 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 tabular-nums">
                  <tr v-if="dash.classroom_history.length === 0">
                    <td colspan="4" class="px-4 py-6 text-center text-slate-500">No classroom attendance records yet.</td>
                  </tr>
                  <tr v-for="c in dash.classroom_history" :key="c.id">
                    <td class="px-4 py-2.5 font-mono">{{ c.date }}</td>
                    <td class="px-4 py-2.5 font-medium text-slate-900">{{ c.subject_name }}</td>
                    <td class="px-4 py-2.5 text-slate-600">{{ c.section_name }}</td>
                    <td class="px-4 py-2.5"><StatusBadge :status="c.status" /></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <form
            v-if="dash.daily_history.length > 0"
            class="bg-white rounded-xl border border-slate-200 p-5 space-y-3"
            @submit.prevent="submitCorrection"
          >
            <h3 class="text-sm font-semibold text-slate-900">Submit Attendance Correction Request</h3>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label for="corr-rec" class="block text-[11px] font-medium text-slate-600 mb-1">Date Record</label>
                <select id="corr-rec" v-model.number="corrForm.target_record_id" required class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                  <option :value="0" disabled>Select Date Record</option>
                  <option v-for="h in dash.daily_history" :key="h.id" :value="h.id">
                    {{ h.date }} ({{ h.status }})
                  </option>
                </select>
              </div>
              <div>
                <label for="corr-status" class="block text-[11px] font-medium text-slate-600 mb-1">Requested Status</label>
                <select id="corr-status" v-model="corrForm.requested_status" class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
                  <option value="EXCUSED">EXCUSED</option>
                  <option value="PRESENT">PRESENT</option>
                </select>
              </div>
              <div>
                <label for="corr-reason" class="block text-[11px] font-medium text-slate-600 mb-1">Reason</label>
                <input
                  id="corr-reason"
                  v-model="corrForm.reason"
                  placeholder="Reason (min 5 chars)"
                  required
                  minlength="5"
                  class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>
            <button type="submit" class="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800">
              Submit Request
            </button>
          </form>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>
