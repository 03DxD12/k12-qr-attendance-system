<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { apiRequest } from '@/services/api'

type Tab = 'student' | 'teacher' | 'parent'
const activeTab = ref<Tab>('student')
const successMsg = ref<string | null>(null)
const errorMsg = ref<string | null>(null)
const submitting = ref(false)

const catalog = ref<{
  school_years: Array<{ id: number; year_name: string; is_active: boolean }>
  grade_levels: Array<{ id: number; grade_name: string }>
  sections: Array<{ id: number; grade_level_id: number; section_name: string }>
}>({ school_years: [], grade_levels: [], sections: [] })

const studentForm = ref({
  student_number: '',
  full_name: '',
  grade_level_id: 0,
  section_id: 0,
  school_year_id: 0,
  email: '',
  username: '',
  password: '',
})

const teacherForm = ref({
  full_name: '',
  employee_number: '',
  email: '',
  username: '',
  contact_info: '',
  password: '',
})

const parentForm = ref({
  full_name: '',
  email: '',
  username: '',
  contact_info: '',
  student_number: '',
  relationship_type: 'Parent/Guardian',
  password: '',
})

const filteredSections = computed(() =>
  catalog.value.sections.filter((s) => s.grade_level_id === studentForm.value.grade_level_id)
)

watch(
  () => studentForm.value.grade_level_id,
  () => {
    const first = filteredSections.value[0]
    studentForm.value.section_id = first ? first.id : 0
  }
)

onMounted(async () => {
  try {
    catalog.value = await apiRequest('/school/catalog')
    const activeYear = catalog.value.school_years.find((y) => y.is_active)
    if (activeYear) studentForm.value.school_year_id = activeYear.id
    if (catalog.value.grade_levels.length > 0) {
      const gradeWithSection = catalog.value.grade_levels.find((g) =>
        catalog.value.sections.some((s) => s.grade_level_id === g.id)
      )
      studentForm.value.grade_level_id = (gradeWithSection || catalog.value.grade_levels[0]).id
      const firstSec = filteredSections.value[0]
      if (firstSec) studentForm.value.section_id = firstSec.id
    }
  } catch {
    // ignore
  }
})

async function submitForm() {
  errorMsg.value = null
  successMsg.value = null
  submitting.value = true
  try {
    let res: { message: string }
    if (activeTab.value === 'student') {
      res = await apiRequest('/auth/register/student', {
        method: 'POST',
        body: JSON.stringify(studentForm.value),
      })
    } else if (activeTab.value === 'teacher') {
      res = await apiRequest('/auth/register/teacher', {
        method: 'POST',
        body: JSON.stringify(teacherForm.value),
      })
    } else {
      res = await apiRequest('/auth/register/parent', {
        method: 'POST',
        body: JSON.stringify(parentForm.value),
      })
    }
    successMsg.value = res.message
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : 'Registration failed'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="min-h-screen bg-[#f8fafc] flex items-center justify-center p-4 sm:p-6">
    <div class="w-full max-w-xl bg-white rounded-2xl border border-slate-200 p-6 sm:p-8">
      <h1 class="text-2xl font-bold tracking-tight text-slate-900">Account Registration</h1>
      <p class="text-sm text-slate-500 mt-1">
        New accounts remain pending until verified by a teacher or school administrator.
      </p>

      <div role="tablist" aria-label="Account role" class="mt-6 grid grid-cols-3 gap-1.5 rounded-xl bg-slate-100 p-1">
        <button
          v-for="tab in (['student', 'teacher', 'parent'] as Tab[])"
          :key="tab"
          role="tab"
          :aria-selected="activeTab === tab"
          type="button"
          class="rounded-lg py-2 text-xs font-semibold capitalize transition-colors"
          :class="activeTab === tab ? 'bg-white text-indigo-600 border border-slate-200' : 'text-slate-600 hover:text-slate-900'"
          @click="activeTab = tab"
        >
          {{ tab }}
        </button>
      </div>

      <form class="mt-6 space-y-4" @submit.prevent="submitForm">
        <template v-if="activeTab === 'student'">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="st-num" class="block text-xs font-medium text-slate-700 mb-1">Student Number</label>
              <input
                id="st-num"
                v-model="studentForm.student_number"
                placeholder="e.g. 2026-0001"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label for="st-name" class="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
              <input
                id="st-name"
                v-model="studentForm.full_name"
                placeholder="Juan Dela Cruz"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label for="st-sy" class="block text-xs font-medium text-slate-700 mb-1">Academic Year</label>
              <select
                id="st-sy"
                v-model.number="studentForm.school_year_id"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option v-for="y in catalog.school_years" :key="y.id" :value="y.id">
                  {{ y.year_name }}
                </option>
              </select>
            </div>
            <div>
              <label for="st-grade" class="block text-xs font-medium text-slate-700 mb-1">Grade Level</label>
              <select
                id="st-grade"
                v-model.number="studentForm.grade_level_id"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option v-for="g in catalog.grade_levels" :key="g.id" :value="g.id">
                  {{ g.grade_name }}
                </option>
              </select>
            </div>
            <div>
              <label for="st-sec" class="block text-xs font-medium text-slate-700 mb-1">Section</label>
              <select
                id="st-sec"
                v-model.number="studentForm.section_id"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option v-if="filteredSections.length === 0" :value="0" disabled>No sections configured</option>
                <option v-for="s in filteredSections" :key="s.id" :value="s.id">
                  {{ s.section_name }}
                </option>
              </select>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="st-email" class="block text-xs font-medium text-slate-700 mb-1">Email Address</label>
              <input
                id="st-email"
                v-model="studentForm.email"
                type="email"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label for="st-user" class="block text-xs font-medium text-slate-700 mb-1">Username</label>
              <input
                id="st-user"
                v-model="studentForm.username"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label for="st-pass" class="block text-xs font-medium text-slate-700 mb-1">Password (min 8 characters)</label>
            <input
              id="st-pass"
              v-model="studentForm.password"
              type="password"
              required
              minlength="8"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </template>

        <template v-else-if="activeTab === 'teacher'">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="t-emp" class="block text-xs font-medium text-slate-700 mb-1">Employee ID</label>
              <input
                id="t-emp"
                v-model="teacherForm.employee_number"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label for="t-name" class="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
              <input
                id="t-name"
                v-model="teacherForm.full_name"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="t-email" class="block text-xs font-medium text-slate-700 mb-1">Email Address</label>
              <input
                id="t-email"
                v-model="teacherForm.email"
                type="email"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label for="t-user" class="block text-xs font-medium text-slate-700 mb-1">Username</label>
              <input
                id="t-user"
                v-model="teacherForm.username"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label for="t-contact" class="block text-xs font-medium text-slate-700 mb-1">Contact Information</label>
            <input
              id="t-contact"
              v-model="teacherForm.contact_info"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label for="t-pass" class="block text-xs font-medium text-slate-700 mb-1">Password (min 8 characters)</label>
            <input
              id="t-pass"
              v-model="teacherForm.password"
              type="password"
              required
              minlength="8"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </template>

        <template v-else>
          <div>
            <label for="p-name" class="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
            <input
              id="p-name"
              v-model="parentForm.full_name"
              required
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="p-email" class="block text-xs font-medium text-slate-700 mb-1">Email Address</label>
              <input
                id="p-email"
                v-model="parentForm.email"
                type="email"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label for="p-user" class="block text-xs font-medium text-slate-700 mb-1">Username</label>
              <input
                id="p-user"
                v-model="parentForm.username"
                required
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="p-stud" class="block text-xs font-medium text-slate-700 mb-1">Child's Student Number</label>
              <input
                id="p-stud"
                v-model="parentForm.student_number"
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label for="p-rel" class="block text-xs font-medium text-slate-700 mb-1">Relationship</label>
              <input
                id="p-rel"
                v-model="parentForm.relationship_type"
                class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label for="p-pass" class="block text-xs font-medium text-slate-700 mb-1">Password (min 8 characters)</label>
            <input
              id="p-pass"
              v-model="parentForm.password"
              type="password"
              required
              minlength="8"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </template>

        <p
          v-if="errorMsg"
          role="alert"
          class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs font-medium text-rose-700"
        >
          {{ errorMsg }}
        </p>
        <p
          v-if="successMsg"
          role="status"
          class="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs font-medium text-emerald-700"
        >
          {{ successMsg }}
        </p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50 transition-colors"
        >
          {{ submitting ? 'Submitting...' : 'Submit Registration' }}
        </button>
      </form>

      <div class="mt-6 pt-4 border-t border-slate-100 text-center">
        <router-link to="/login" class="text-xs font-semibold text-indigo-600 hover:text-indigo-700">
          Back to Sign In
        </router-link>
      </div>
    </div>
  </main>
</template>
