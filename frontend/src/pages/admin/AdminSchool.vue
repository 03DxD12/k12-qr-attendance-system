<script setup lang="ts">
import { onMounted, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

const years = ref<Array<{ id: number; year_name: string; is_active: boolean }>>([])
const grades = ref<Array<{ id: number; grade_name: string; level_order: number }>>([])
const sections = ref<Array<{ id: number; grade_name: string; section_name: string; adviser_name?: string }>>([])
const subjects = ref<Array<{ id: number; subject_code: string; subject_name: string }>>([])
const teachers = ref<Array<{ id: number; full_name: string; employee_number: string }>>([])
const students = ref<Array<{ id: number; student_number: string; full_name: string; verification_status: string; section_name?: string; grade_level?: string }>>([])

const newSection = ref({ grade_level_id: 0, section_name: '', adviser_teacher_id: null as number | null })
const newSubject = ref({ subject_code: '', subject_name: '' })
const newAssignment = ref({ teacher_id: 0, section_id: 0, subject_id: 0, school_year_id: 0 })
const msg = ref<string | null>(null)

async function loadAll() {
  const [y, g, sec, sub, t, st] = await Promise.all([
    apiRequest<typeof years.value>('/school/academic-years'),
    apiRequest<typeof grades.value>('/school/grade-levels'),
    apiRequest<typeof sections.value>('/school/sections'),
    apiRequest<typeof subjects.value>('/school/subjects'),
    apiRequest<typeof teachers.value>('/school/teachers'),
    apiRequest<typeof students.value>('/school/students'),
  ])
  years.value = y
  grades.value = g
  sections.value = sec
  subjects.value = sub
  teachers.value = t
  students.value = st
  if (g.length && !newSection.value.grade_level_id) newSection.value.grade_level_id = g[0].id
  const activeY = y.find((item) => item.is_active)
  if (activeY) newAssignment.value.school_year_id = activeY.id
}

onMounted(loadAll)

async function createSection() {
  await apiRequest('/school/sections', { method: 'POST', body: JSON.stringify(newSection.value) })
  newSection.value.section_name = ''
  msg.value = 'Section created'
  await loadAll()
}

async function createSubject() {
  await apiRequest('/school/subjects', { method: 'POST', body: JSON.stringify(newSubject.value) })
  newSubject.value = { subject_code: '', subject_name: '' }
  msg.value = 'Subject created'
  await loadAll()
}

async function assignTeacher() {
  await apiRequest('/school/teacher-assignments', {
    method: 'POST',
    body: JSON.stringify(newAssignment.value),
  })
  msg.value = 'Teacher assigned to class'
}

async function generateQR(studentId: number) {
  await apiRequest(`/qr/students/${studentId}/generate`, { method: 'POST' })
  msg.value = 'QR code generated/replaced for student'
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">School & Enrollment Management</h1>
        <p class="text-sm text-slate-500">Configure sections, subjects, teacher assignments, and student QR credentials</p>
      </div>

      <p v-if="msg" class="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{{ msg }}</p>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form class="bg-white rounded-xl border border-slate-200 p-5 space-y-3" @submit.prevent="createSection">
          <h2 class="text-base font-semibold text-slate-900">Add Section</h2>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <select v-model.number="newSection.grade_level_id" class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
              <option v-for="g in grades" :key="g.id" :value="g.id">{{ g.grade_name }}</option>
            </select>
            <input
              v-model="newSection.section_name"
              placeholder="Section Name (e.g. Mabini)"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button type="submit" class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white">
            Save Section
          </button>
        </form>

        <form class="bg-white rounded-xl border border-slate-200 p-5 space-y-3" @submit.prevent="createSubject">
          <h2 class="text-base font-semibold text-slate-900">Add Subject</h2>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              v-model="newSubject.subject_code"
              placeholder="Code (e.g. FIL10)"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              v-model="newSubject.subject_name"
              placeholder="Subject Name"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button type="submit" class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white">
            Save Subject
          </button>
        </form>
      </div>

      <form class="bg-white rounded-xl border border-slate-200 p-5 space-y-3" @submit.prevent="assignTeacher">
        <h2 class="text-base font-semibold text-slate-900">Assign Teacher to Section & Subject</h2>
        <div class="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <select v-model.number="newAssignment.teacher_id" required class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option :value="0" disabled>Select Teacher</option>
            <option v-for="t in teachers" :key="t.id" :value="t.id">{{ t.full_name }}</option>
          </select>
          <select v-model.number="newAssignment.section_id" required class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option :value="0" disabled>Select Section</option>
            <option v-for="s in sections" :key="s.id" :value="s.id">{{ s.grade_name }} - {{ s.section_name }}</option>
          </select>
          <select v-model.number="newAssignment.subject_id" required class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option :value="0" disabled>Select Subject</option>
            <option v-for="sub in subjects" :key="sub.id" :value="sub.id">{{ sub.subject_code }} - {{ sub.subject_name }}</option>
          </select>
          <button type="submit" class="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">
            Assign Teacher
          </button>
        </div>
      </form>

      <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-200">
          <h2 class="text-base font-semibold text-slate-900">Enrolled Students & QR Credentials</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-sm">
            <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-3">Student No.</th>
                <th class="px-4 py-3">Full Name</th>
                <th class="px-4 py-3">Grade / Section</th>
                <th class="px-4 py-3">Verification</th>
                <th class="px-4 py-3 text-right">QR Action</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="st in students" :key="st.id">
                <td class="px-4 py-3 font-mono text-xs">{{ st.student_number }}</td>
                <td class="px-4 py-3 font-medium">{{ st.full_name }}</td>
                <td class="px-4 py-3 text-slate-600">{{ st.grade_level }} {{ st.section_name }}</td>
                <td class="px-4 py-3"><StatusBadge :status="st.verification_status" /></td>
                <td class="px-4 py-3 text-right">
                  <button
                    type="button"
                    class="text-xs font-semibold text-indigo-600 hover:underline"
                    @click="generateQR(st.id)"
                  >
                    Generate / Replace QR
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </DashboardLayout>
</template>

