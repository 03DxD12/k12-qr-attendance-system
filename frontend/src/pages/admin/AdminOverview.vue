<script setup lang="ts">
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Title,
  Tooltip,
} from 'chart.js'
import { computed, onMounted, ref } from 'vue'
import { Bar } from 'vue-chartjs'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend)

interface AdminDashboardData {
  total_students: number
  total_teachers: number
  total_sections: number
  total_classes: number
  present_today: number
  late_today: number
  absent_today: number
  excused_today: number
  attendance_percentage: number
  trend: Array<{ date: string; present: number; late: number; absent: number }>
}

const data = ref<AdminDashboardData | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    data.value = await apiRequest<AdminDashboardData>('/reports/dashboard/admin')
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Failed to load dashboard'
  } finally {
    loading.value = false
  }
})

const chartData = computed(() => {
  const t = data.value?.trend || []
  return {
    labels: t.map((d) => d.date),
    datasets: [
      { label: 'Present', backgroundColor: '#10b981', data: t.map((d) => d.present) },
      { label: 'Late', backgroundColor: '#f59e0b', data: t.map((d) => d.late) },
      { label: 'Absent', backgroundColor: '#ef4444', data: t.map((d) => d.absent) },
    ],
  }
})
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold tracking-tight text-slate-900">Administrator Overview</h1>
          <p class="text-sm text-slate-500 mt-1">School-wide attendance and operational summary</p>
        </div>
        <div class="flex gap-2">
          <router-link
            to="/admin/users"
            class="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Review Pending Users
          </router-link>
          <router-link
            to="/attendance"
            class="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            Open Gate Scanner
          </router-link>
        </div>
      </div>

      <p v-if="error" role="alert" class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-sm text-rose-700">
        {{ error }}
      </p>

      <div v-if="loading" class="text-sm text-slate-500 py-8">Loading school metrics...</div>

      <template v-else-if="data">
        <!-- Unified Operational Strip -->
        <div class="bg-white rounded-xl border border-slate-200 grid grid-cols-2 lg:grid-cols-5 divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
          <div class="p-4 sm:p-5">
            <p class="text-xs font-medium text-slate-500">Attendance Rate</p>
            <p class="mt-1.5 text-2xl font-bold text-indigo-600 tabular-nums">{{ data.attendance_percentage }}%</p>
          </div>
          <div class="p-4 sm:p-5">
            <p class="text-xs font-medium text-slate-500">Present Today</p>
            <p class="mt-1.5 text-2xl font-bold text-emerald-600 tabular-nums">{{ data.present_today }}</p>
          </div>
          <div class="p-4 sm:p-5">
            <p class="text-xs font-medium text-slate-500">Late Today</p>
            <p class="mt-1.5 text-2xl font-bold text-amber-600 tabular-nums">{{ data.late_today }}</p>
          </div>
          <div class="p-4 sm:p-5">
            <p class="text-xs font-medium text-slate-500">Absent Today</p>
            <p class="mt-1.5 text-2xl font-bold text-rose-600 tabular-nums">{{ data.absent_today }}</p>
          </div>
          <div class="p-4 sm:p-5 col-span-2 lg:col-span-1">
            <p class="text-xs font-medium text-slate-500">Enrolled Students</p>
            <p class="mt-1.5 text-2xl font-bold text-slate-900 tabular-nums">{{ data.total_students }}</p>
          </div>
        </div>

        <!-- Asymmetric Chart + Structure Summary -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div class="lg:col-span-8 bg-white rounded-xl border border-slate-200 p-5">
            <h2 class="text-base font-semibold text-slate-900 mb-4">7-Day Attendance Trend</h2>
            <div class="h-72">
              <Bar :data="chartData" :options="{ responsive: true, maintainAspectRatio: false }" />
            </div>
          </div>

          <div class="lg:col-span-4 bg-white rounded-xl border border-slate-200 p-5 flex flex-col justify-between space-y-4">
            <div>
              <h2 class="text-base font-semibold text-slate-900">School Structure</h2>
              <p class="text-xs text-slate-500 mt-0.5">Active academic configuration</p>
              <dl class="mt-4 divide-y divide-slate-100 text-sm">
                <div class="py-3 flex items-center justify-between">
                  <dt class="text-slate-600">Teachers</dt>
                  <dd class="font-semibold text-slate-900 tabular-nums">{{ data.total_teachers }}</dd>
                </div>
                <div class="py-3 flex items-center justify-between">
                  <dt class="text-slate-600">Sections</dt>
                  <dd class="font-semibold text-slate-900 tabular-nums">{{ data.total_sections }}</dd>
                </div>
                <div class="py-3 flex items-center justify-between">
                  <dt class="text-slate-600">Assigned Classes</dt>
                  <dd class="font-semibold text-slate-900 tabular-nums">{{ data.total_classes }}</dd>
                </div>
                <div class="py-3 flex items-center justify-between">
                  <dt class="text-slate-600">Excused Today</dt>
                  <dd class="font-semibold text-sky-600 tabular-nums">{{ data.excused_today }}</dd>
                </div>
              </dl>
            </div>
            <router-link
              to="/admin/reports"
              class="block text-center rounded-lg border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              View Full Reports &amp; Exports
            </router-link>
          </div>
        </div>
      </template>
    </div>
  </DashboardLayout>
</template>
