<script setup lang="ts">
import { onMounted, ref } from 'vue'
import QrScannerWidget from '@/components/QrScannerWidget.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

interface Assignment {
  id: number
  section_id: number
  section_name: string
  grade_name: string
  subject_id: number
  subject_code: string
  subject_name: string
  school_year_id: number
}

interface SessionItem {
  id: number
  section_name: string
  grade_name: string
  subject_name: string
  attendance_date: string
  status: string
}

interface ClassroomRecord {
  id: number
  student_number: string
  full_name: string
  status: string
  time_in?: string
}

const assignments = ref<Assignment[]>([])
const selectedAssignmentId = ref(0)
const activeSession = ref<SessionItem | null>(null)
const records = ref<ClassroomRecord[]>([])
const scanMsg = ref<string | null>(null)
const scanErr = ref<string | null>(null)

onMounted(async () => {
  assignments.value = await apiRequest('/school/teacher-assignments')
  if (assignments.value.length) selectedAssignmentId.value = assignments.value[0].id
})

async function openSession() {
  const a = assignments.value.find((item) => item.id === selectedAssignmentId.value)
  if (!a) return
  scanErr.value = null
  activeSession.value = await apiRequest<SessionItem>('/classroom-attendance/sessions', {
    method: 'POST',
    body: JSON.stringify({
      section_id: a.section_id,
      subject_id: a.subject_id,
      school_year_id: a.school_year_id,
    }),
  })
  records.value = []
}

async function handleScan(qrPayload: string) {
  if (!activeSession.value) return
  scanErr.value = null
  scanMsg.value = null
  try {
    const rec = await apiRequest<ClassroomRecord>(
      `/classroom-attendance/sessions/${activeSession.value.id}/scan`,
      { method: 'POST', body: JSON.stringify({ qr_payload: qrPayload }) }
    )
    scanMsg.value = `Recorded ${rec.full_name} (${rec.status})`
    records.value = await apiRequest(`/classroom-attendance/sessions/${activeSession.value.id}/records`)
  } catch (e) {
    scanErr.value = e instanceof Error ? e.message : 'Scan failed'
  }
}

async function closeSession() {
  if (!activeSession.value) return
  activeSession.value = await apiRequest<SessionItem>(
    `/classroom-attendance/sessions/${activeSession.value.id}/close`,
    { method: 'POST' }
  )
  records.value = await apiRequest(`/classroom-attendance/sessions/${activeSession.value.id}/records`)
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Classroom Attendance Session</h1>
        <p class="text-sm text-slate-500">Independent subject-based attendance for your assigned classes</p>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-5 flex flex-wrap items-end gap-3">
        <div class="flex-1 min-w-[220px]">
          <label class="block text-xs font-medium text-slate-600 mb-1">Select Assigned Class & Subject</label>
          <select v-model.number="selectedAssignmentId" class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option v-for="a in assignments" :key="a.id" :value="a.id">
              {{ a.grade_name }} {{ a.section_name }} — {{ a.subject_code }} ({{ a.subject_name }})
            </option>
          </select>
        </div>
        <button
          type="button"
          class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          @click="openSession"
        >
          Open New Session
        </button>
        <button
          v-if="activeSession && activeSession.status === 'OPEN'"
          type="button"
          class="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
          @click="closeSession"
        >
          Close & Finalize Session
        </button>
      </div>

      <div v-if="activeSession" class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <div class="flex items-center justify-between">
            <h2 class="text-base font-semibold text-slate-900">
              {{ activeSession.grade_name }} {{ activeSession.section_name }} · {{ activeSession.subject_name }}
            </h2>
            <StatusBadge :status="activeSession.status" />
          </div>
          <QrScannerWidget :disabled="activeSession.status !== 'OPEN'" @scan="handleScan" />
          <p v-if="scanMsg" class="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-700">{{ scanMsg }}</p>
          <p v-if="scanErr" class="rounded-lg bg-rose-50 p-3 text-xs text-rose-700">{{ scanErr }}</p>
        </div>

        <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <div class="px-5 py-4 border-b border-slate-200">
            <h2 class="text-base font-semibold text-slate-900">Live Session Roster ({{ records.length }})</h2>
          </div>
          <div class="overflow-x-auto">
            <table class="min-w-full divide-y divide-slate-200 text-sm">
              <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                <tr>
                  <th class="px-4 py-2.5">Student</th>
                  <th class="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <tr v-for="r in records" :key="r.id">
                  <td class="px-4 py-2.5">
                    <div class="font-medium">{{ r.full_name }}</div>
                    <div class="text-xs font-mono text-slate-500">{{ r.student_number }}</div>
                  </td>
                  <td class="px-4 py-2.5"><StatusBadge :status="r.status" /></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

