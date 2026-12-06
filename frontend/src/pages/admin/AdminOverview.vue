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
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    data.value = await apiRequest<AdminDashboardData>('/reports/dashboard/admin')
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Failed to load dashboard'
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
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Administrator Overview</h1>
        <p class="text-sm text-slate-500">School-wide attendance and operational summary</p>
      </div>

      <p v-if="error" class="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{{ error }}</p>

      <div v-if="data" class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="bg-white rounded-xl border border-slate-200 p-4">
          <p class="text-xs font-medium text-slate-500">Total Enrolled Students</p>
          <p class="mt-1 text-2xl font-bold text-slate-900">{{ data.total_students }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-4">
          <p class="text-xs font-medium text-slate-500">Present Today</p>
          <p class="mt-1 text-2xl font-bold text-emerald-600">{{ data.present_today }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-4">
          <p class="text-xs font-medium text-slate-500">Late Today</p>
          <p class="mt-1 text-2xl font-bold text-amber-600">{{ data.late_today }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-4">
          <p class="text-xs font-medium text-slate-500">Attendance Rate</p>
          <p class="mt-1 text-2xl font-bold text-indigo-600">{{ data.attendance_percentage }}%</p>
        </div>
      </div>

      <div v-if="data" class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div class="bg-white rounded-xl border border-slate-200 p-4">
          <p class="text-xs font-medium text-slate-500">Teachers</p>
          <p class="mt-1 text-xl font-semibold text-slate-900">{{ data.total_teachers }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-4">
          <p class="text-xs font-medium text-slate-500">Sections</p>
          <p class="mt-1 text-xl font-semibold text-slate-900">{{ data.total_sections }}</p>
        </div>
        <div class="bg-white rounded-xl border border-slate-200 p-4">
          <p class="text-xs font-medium text-slate-500">Assigned Classes</p>
          <p class="mt-1 text-xl font-semibold text-slate-900">{{ data.total_classes }}</p>
        </div>
      </div>

      <div v-if="data" class="bg-white rounded-xl border border-slate-200 p-5">
        <h2 class="text-base font-semibold text-slate-900 mb-4">7-Day Attendance Trend</h2>
        <div class="h-72">
          <Bar :data="chartData" :options="{ responsive: true, maintainAspectRatio: false }" />
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

