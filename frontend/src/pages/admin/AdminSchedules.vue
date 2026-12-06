<script setup lang="ts">
import { onMounted, ref } from 'vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

interface ScheduleRow {
  id: number
  name: string
  school_shift: string
  schedule_type: string
  applicable_days: string
  official_arrival_time: string
  late_threshold_time: string
  attendance_cutoff_time: string
  scheduled_dismissal_time: string
}

const schedules = ref<ScheduleRow[]>([])
const years = ref<Array<{ id: number; year_name: string; is_active: boolean }>>([])
const msg = ref<string | null>(null)

const form = ref({
  name: '',
  school_year_id: 0,
  school_shift: 'MORNING',
  schedule_type: 'REGULAR',
  specific_date: null as string | null,
  applicable_days: 'MON,TUE,WED,THU,FRI',
  start_time: '07:30:00',
  official_arrival_time: '07:30:00',
  grace_period_minutes: 10,
  late_threshold_time: '07:45:00',
  attendance_cutoff_time: '09:30:00',
  scheduled_dismissal_time: '16:00:00',
})

async function loadData() {
  const [s, y] = await Promise.all([
    apiRequest<ScheduleRow[]>('/schedules/'),
    apiRequest<typeof years.value>('/school/academic-years'),
  ])
  schedules.value = s
  years.value = y
  const active = y.find((item) => item.is_active)
  if (active) form.value.school_year_id = active.id
}

onMounted(loadData)

async function createSchedule() {
  const payload = { ...form.value, specific_date: form.value.specific_date || null }
  await apiRequest('/schedules/', { method: 'POST', body: JSON.stringify(payload) })
  msg.value = 'Schedule created'
  form.value.name = ''
  await loadData()
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Schedules & Attendance Policies</h1>
        <p class="text-sm text-slate-500">Configure shifts, grace periods, late thresholds, holidays, and suspensions (Asia/Manila)</p>
      </div>

      <p v-if="msg" class="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{{ msg }}</p>

      <form class="bg-white rounded-xl border border-slate-200 p-5 space-y-4" @submit.prevent="createSchedule">
        <h2 class="text-base font-semibold text-slate-900">Create Schedule</h2>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            v-model="form.name"
            placeholder="Schedule Name (e.g. Afternoon Shift)"
            required
            class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select v-model="form.school_shift" class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option value="MORNING">Morning Shift</option>
            <option value="AFTERNOON">Afternoon Shift</option>
            <option value="WHOLE_DAY">Whole Day</option>
          </select>
          <select v-model="form.schedule_type" class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option value="REGULAR">Regular</option>
            <option value="SPECIAL">Special</option>
            <option value="EXAM">Examination</option>
            <option value="HALF_DAY">Half-Day</option>
            <option value="HOLIDAY">Holiday</option>
            <option value="SUSPENSION">Class Suspension</option>
          </select>
          <input v-model="form.applicable_days" placeholder="MON,TUE,WED,THU,FRI" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input v-model="form.official_arrival_time" type="time" step="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input v-model="form.late_threshold_time" type="time" step="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input v-model="form.attendance_cutoff_time" type="time" step="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input v-model="form.scheduled_dismissal_time" type="time" step="1" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          <input v-model="form.specific_date" type="date" class="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <button type="submit" class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white">
          Save Schedule
        </button>
      </form>

      <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-200">
          <h2 class="text-base font-semibold text-slate-900">Active Schedules</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-sm">
            <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-3">Name</th>
                <th class="px-4 py-3">Shift / Type</th>
                <th class="px-4 py-3">Days</th>
                <th class="px-4 py-3">Arrival / Late</th>
                <th class="px-4 py-3">Cutoff / Dismissal</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="s in schedules" :key="s.id">
                <td class="px-4 py-3 font-medium">{{ s.name }}</td>
                <td class="px-4 py-3 text-xs">{{ s.school_shift }} · {{ s.schedule_type }}</td>
                <td class="px-4 py-3 text-xs">{{ s.applicable_days }}</td>
                <td class="px-4 py-3 font-mono text-xs">{{ s.official_arrival_time }} / {{ s.late_threshold_time }}</td>
                <td class="px-4 py-3 font-mono text-xs">{{ s.attendance_cutoff_time }} / {{ s.scheduled_dismissal_time }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

