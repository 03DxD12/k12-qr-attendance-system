<script setup lang="ts">
import { Download } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

interface ReportRow {
  id: number
  date: string
  student_number: string
  student_name: string
  time_in: string
  time_out: string
  status: string
}

interface AuditRow {
  id: number
  actor_user_id: number | null
  action: string
  entity_type: string
  entity_id: string | null
  reason: string | null
  created_at: string
}

const rows = ref<ReportRow[]>([])
const audits = ref<AuditRow[]>([])
const startDate = ref('')
const endDate = ref('')

async function loadReports() {
  const params = new URLSearchParams()
  if (startDate.value) params.set('start_date', startDate.value)
  if (endDate.value) params.set('end_date', endDate.value)
  const qs = params.toString() ? `?${params.toString()}` : ''
  const [rep, aud] = await Promise.all([
    apiRequest<ReportRow[]>(`/reports/attendance${qs}`),
    apiRequest<AuditRow[]>('/admin/audit-logs?limit=30'),
  ])
  rows.value = rep
  audits.value = aud
}

onMounted(loadReports)

function downloadExport(fmt: 'pdf' | 'xlsx' | 'csv') {
  const params = new URLSearchParams()
  if (startDate.value) params.set('start_date', startDate.value)
  if (endDate.value) params.set('end_date', endDate.value)
  const qs = params.toString() ? `?${params.toString()}` : ''
  window.open(`/api/v1/reports/export/${fmt}${qs}`, '_blank')
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-slate-900">Attendance Reports & Audit Logs</h1>
          <p class="text-sm text-slate-500">Filter, export (PDF/Excel/CSV), and inspect security audit trails</p>
        </div>
        <div class="flex gap-2">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            @click="downloadExport('csv')"
          >
            <Download class="h-3.5 w-3.5" /> CSV
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            @click="downloadExport('xlsx')"
          >
            <Download class="h-3.5 w-3.5" /> Excel
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            @click="downloadExport('pdf')"
          >
            <Download class="h-3.5 w-3.5" /> PDF
          </button>
        </div>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 p-4 flex flex-wrap items-end gap-3">
        <div>
          <label class="block text-xs font-medium text-slate-600 mb-1">Start Date</label>
          <input v-model="startDate" type="date" class="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
        </div>
        <div>
          <label class="block text-xs font-medium text-slate-600 mb-1">End Date</label>
          <input v-model="endDate" type="date" class="rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
        </div>
        <button
          type="button"
          class="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
          @click="loadReports"
        >
          Apply Filters
        </button>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-sm">
            <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-3">Date</th>
                <th class="px-4 py-3">Student No.</th>
                <th class="px-4 py-3">Name</th>
                <th class="px-4 py-3">Time-In</th>
                <th class="px-4 py-3">Time-Out</th>
                <th class="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-if="rows.length === 0">
                <td colspan="6" class="px-4 py-6 text-center text-slate-500">No attendance records found</td>
              </tr>
              <tr v-for="r in rows" :key="r.id">
                <td class="px-4 py-3 font-mono text-xs">{{ r.date }}</td>
                <td class="px-4 py-3 font-mono text-xs">{{ r.student_number }}</td>
                <td class="px-4 py-3 font-medium">{{ r.student_name }}</td>
                <td class="px-4 py-3 text-xs">{{ r.time_in }}</td>
                <td class="px-4 py-3 text-xs">{{ r.time_out }}</td>
                <td class="px-4 py-3"><StatusBadge :status="r.status" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-200">
          <h2 class="text-base font-semibold text-slate-900">Recent Audit Logs</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-xs">
            <thead class="bg-slate-50 text-left font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-2.5">Timestamp</th>
                <th class="px-4 py-2.5">Action</th>
                <th class="px-4 py-2.5">Entity</th>
                <th class="px-4 py-2.5">Reason</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="a in audits" :key="a.id">
                <td class="px-4 py-2.5 font-mono">{{ a.created_at }}</td>
                <td class="px-4 py-2.5 font-semibold text-slate-800">{{ a.action }}</td>
                <td class="px-4 py-2.5">{{ a.entity_type }} #{{ a.entity_id }}</td>
                <td class="px-4 py-2.5 text-slate-600">{{ a.reason || '-' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

