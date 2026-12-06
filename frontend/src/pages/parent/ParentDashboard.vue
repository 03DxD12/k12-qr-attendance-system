<script setup lang="ts">
import { onMounted, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

const children = ref<
  Array<{
    student_id: number
    student_number: string
    full_name: string
    grade_level?: string
    section?: string
    relationship_type: string
    verification_status: string
  }>
>([])

const selectedAttendance = ref<{
  student_name: string
  daily_history: Array<{ date: string; status: string; time_in?: string; time_out?: string }>
  classroom_history: Array<{ date: string; subject_name: string; status: string }>
} | null>(null)

async function loadChildren() {
  children.value = await apiRequest('/parent/children')
}

onMounted(loadChildren)

async function viewChild(studentId: number) {
  selectedAttendance.value = await apiRequest(`/parent/children/${studentId}/attendance`)
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Parent / Guardian Portal</h1>
        <p class="text-sm text-slate-500">Monitor your verified child's school entrance, exit, and class attendance</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div
          v-for="c in children"
          :key="c.student_id"
          class="bg-white rounded-xl border border-slate-200 p-5 flex items-center justify-between"
        >
          <div>
            <p class="font-semibold text-slate-900">{{ c.full_name }}</p>
            <p class="text-xs font-mono text-slate-500">{{ c.student_number }} · {{ c.grade_level }} {{ c.section }}</p>
            <div class="mt-2"><StatusBadge :status="c.verification_status" /></div>
          </div>
          <button
            v-if="c.verification_status === 'VERIFIED'"
            type="button"
            class="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white"
            @click="viewChild(c.student_id)"
          >
            View Attendance
          </button>
        </div>
      </div>

      <div v-if="selectedAttendance" class="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <h2 class="text-base font-semibold text-slate-900">{{ selectedAttendance.student_name }} — Attendance History</h2>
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
              <tr v-for="(d, idx) in selectedAttendance.daily_history" :key="idx">
                <td class="px-4 py-2.5 font-mono">{{ d.date }}</td>
                <td class="px-4 py-2.5 font-mono">{{ d.time_in || '-' }}</td>
                <td class="px-4 py-2.5 font-mono">{{ d.time_out || '-' }}</td>
                <td class="px-4 py-2.5"><StatusBadge :status="d.status" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

