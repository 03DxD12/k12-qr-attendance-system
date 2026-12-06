<script setup lang="ts">
import { onMounted, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

const dash = ref<{
  assigned_classes_count: number
  enrolled_students_count: number
  recent_sessions: Array<{
    id: number
    section_name: string
    subject_name: string
    attendance_date: string
    status: string
  }>
} | null>(null)

onMounted(async () => {
  dash.value = await apiRequest('/reports/dashboard/teacher')
})
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Teacher Dashboard</h1>
        <p class="text-sm text-slate-500">Manage your assigned classes and subject attendance</p>
      </div>

      <div v-if="dash" class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div class="bg-white rounded-xl border border-slate-200 p-5">
          <p class="text-xs font-medium text-slate-500">Assigned Classes</p>
          <p class="mt-1 text-2xl font-bold text-slate-900">{{ dash.assigned_classes_count }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-5">
          <p class="text-xs font-medium text-slate-500">Enrolled Students</p>
          <p class="mt-1 text-2xl font-bold text-indigo-600">{{ dash.enrolled_students_count }}</p>
        </div>
      </div>

      <div v-if="dash" class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <h2 class="text-base font-semibold text-slate-900">Recent Classroom Sessions</h2>
          <router-link
            to="/teacher/classroom"
            class="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            Open Classroom Scanner
          </router-link>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-sm">
            <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-3">Date</th>
                <th class="px-4 py-3">Section</th>
                <th class="px-4 py-3">Subject</th>
                <th class="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="s in dash.recent_sessions" :key="s.id">
                <td class="px-4 py-3 font-mono text-xs">{{ s.attendance_date }}</td>
                <td class="px-4 py-3 font-medium">{{ s.section_name }}</td>
                <td class="px-4 py-3">{{ s.subject_name }}</td>
                <td class="px-4 py-3"><StatusBadge :status="s.status" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

