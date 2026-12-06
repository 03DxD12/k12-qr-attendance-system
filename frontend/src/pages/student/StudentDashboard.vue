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

const corrForm = ref({ target_record_id: 0, requested_status: 'EXCUSED', reason: '' })
const msg = ref<string | null>(null)
const qrImageUrl = '/api/v1/qr/my-qr/image'

onMounted(async () => {
  const [q, d] = await Promise.all([
    apiRequest<typeof qrMeta.value>('/qr/my-qr'),
    apiRequest<typeof dash.value>('/reports/dashboard/student'),
  ])
  qrMeta.value = q
  dash.value = d
})

function printId() {
  window.print()
}

async function requestReplacement() {
  await apiRequest('/qr/my-qr/request-replacement', {
    method: 'POST',
    body: JSON.stringify({ reason: 'Student requested QR replacement' }),
  })
  msg.value = 'QR replacement request submitted'
}

async function submitCorrection() {
  if (!corrForm.value.target_record_id) return
  await apiRequest('/corrections/', {
    method: 'POST',
    body: JSON.stringify({
      target_type: 'DAILY_SUMMARY',
      target_record_id: corrForm.value.target_record_id,
      requested_status: corrForm.value.requested_status,
      reason: corrForm.value.reason,
    }),
  })
  msg.value = 'Attendance correction request submitted'
  corrForm.value.reason = ''
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Student Portal & Digital ID</h1>
        <p class="text-sm text-slate-500">Your personal QR credential, daily gate attendance, and classroom attendance</p>
      </div>

      <p v-if="msg" class="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{{ msg }}</p>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <!-- Digital Student ID & QR -->
        <div v-if="qrMeta" class="bg-white rounded-2xl border border-slate-200 p-6 flex flex-col items-center text-center space-y-4">
          <div>
            <p class="text-xs font-semibold uppercase tracking-wider text-indigo-600">Digital Student ID</p>
            <h2 class="text-lg font-bold text-slate-900 mt-1">{{ qrMeta.full_name }}</h2>
            <p class="text-xs font-mono text-slate-500">{{ qrMeta.student_number }}</p>
            <p class="text-xs text-slate-600">{{ qrMeta.grade_level }} {{ qrMeta.section }}</p>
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
              class="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Download class="h-3.5 w-3.5" /> Download QR
            </a>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              @click="printId"
            >
              <Printer class="h-3.5 w-3.5" /> Print ID
            </button>
          </div>
          <button
            type="button"
            class="text-xs text-slate-500 hover:text-indigo-600 underline"
            @click="requestReplacement"
          >
            Request QR Replacement
          </button>
        </div>

        <!-- Today's Summary & History -->
        <div v-if="dash" class="lg:col-span-2 space-y-6">
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div class="bg-white rounded-xl border border-slate-200 p-4">
              <p class="text-xs text-slate-500">Today's Gate Status</p>
              <div class="mt-2"><StatusBadge :status="dash.today.status" /></div>
            </div>
            <div class="bg-white rounded-xl border border-slate-200 p-4">
              <p class="text-xs text-slate-500">Time-In / Time-Out</p>
              <p class="mt-1 text-xs font-mono text-slate-800">
                In: {{ dash.today.time_in || '-' }}<br />
                Out: {{ dash.today.time_out || '-' }}
              </p>
            </div>
            <div class="bg-white rounded-xl border border-slate-200 p-4">
              <p class="text-xs text-slate-500">Attendance Percentage</p>
              <p class="mt-1 text-2xl font-bold text-indigo-600">{{ dash.attendance_percentage }}%</p>
            </div>
          </div>

          <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
            <div class="px-5 py-3 border-b border-slate-200">
              <h3 class="text-sm font-semibold text-slate-900">Daily School Attendance History</h3>
            </div>
            <div class="overflow-x-auto">
              <table class="min-w-full divide-y divide-slate-200 text-xs">
                <thead class="bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th class="px-4 py-2.5">Date</th>
                    <th class="px-4 py-2.5">Time-In</th>
                    <th class="px-4 py-2.5">Time-Out</th>
                    <th class="px-4 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr v-for="h in dash.daily_history" :key="h.id">
                    <td class="px-4 py-2.5 font-mono">{{ h.date }}</td>
                    <td class="px-4 py-2.5 font-mono">{{ h.time_in || '-' }}</td>
                    <td class="px-4 py-2.5 font-mono">{{ h.time_out || '-' }}</td>
                    <td class="px-4 py-2.5"><StatusBadge :status="h.status" /></td>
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
              <select v-model.number="corrForm.target_record_id" required class="rounded-lg border border-slate-300 px-3 py-2 text-xs">
                <option :value="0" disabled>Select Date Record</option>
                <option v-for="h in dash.daily_history" :key="h.id" :value="h.id">
                  {{ h.date }} ({{ h.status }})
                </option>
              </select>
              <select v-model="corrForm.requested_status" class="rounded-lg border border-slate-300 px-3 py-2 text-xs">
                <option value="EXCUSED">EXCUSED</option>
                <option value="PRESENT">PRESENT</option>
              </select>
              <input
                v-model="corrForm.reason"
                placeholder="Reason (min 5 chars)"
                required
                minlength="5"
                class="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <button type="submit" class="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white">
              Submit Request
            </button>
          </form>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>
