<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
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

onMounted(async () => {
  try {
    catalog.value = await apiRequest('/school/catalog')
    const activeYear = catalog.value.school_years.find((y) => y.is_active)
    if (activeYear) studentForm.value.school_year_id = activeYear.id
    if (catalog.value.grade_levels.length > 0) {
      studentForm.value.grade_level_id = catalog.value.grade_levels[0].id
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
  <div class="min-h-screen bg-slate-100 flex items-center justify-center p-4">
    <div class="w-full max-w-lg bg-white rounded-2xl shadow-sm border border-slate-200 p-6 sm:p-8">
      <h1 class="text-xl font-bold text-slate-900">Account Registration</h1>
      <p class="text-xs text-slate-500 mt-1">
        Accounts require verification by a teacher or school administrator before full access.
      </p>

      <div class="mt-5 grid grid-cols-3 gap-2 rounded-lg bg-slate-100 p-1">
        <button
          v-for="tab in (['student', 'teacher', 'parent'] as Tab[])"
          :key="tab"
          type="button"
          class="rounded-md py-2 text-xs font-semibold capitalize transition-colors"
          :class="activeTab === tab ? 'bg-white text-indigo-600 shadow-sm' : 'text-slate-600'"
          @click="activeTab = tab"
        >
          {{ tab }}
        </button>
      </div>

      <form class="mt-5 space-y-3" @submit.prevent="submitForm">
        <template v-if="activeTab === 'student'">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              v-model="studentForm.student_number"
              placeholder="Student Number (e.g. 2026-0001)"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              v-model="studentForm.full_name"
              placeholder="Full Name"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <select
              v-model.number="studentForm.school_year_id"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option v-for="y in catalog.school_years" :key="y.id" :value="y.id">
                {{ y.year_name }}
              </option>
            </select>
            <select
              v-model.number="studentForm.grade_level_id"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option v-for="g in catalog.grade_levels" :key="g.id" :value="g.id">
                {{ g.grade_name }}
              </option>
            </select>
            <select
              v-model.number="studentForm.section_id"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option v-for="s in filteredSections" :key="s.id" :value="s.id">
                {{ s.section_name }}
              </option>
            </select>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              v-model="studentForm.email"
              type="email"
              placeholder="Email Address"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              v-model="studentForm.username"
              placeholder="Username"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <input
            v-model="studentForm.password"
            type="password"
            placeholder="Password (min 8 chars)"
            required
            minlength="8"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </template>

        <template v-else-if="activeTab === 'teacher'">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              v-model="teacherForm.employee_number"
              placeholder="Employee ID"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              v-model="teacherForm.full_name"
              placeholder="Full Name"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              v-model="teacherForm.email"
              type="email"
              placeholder="Email Address"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              v-model="teacherForm.username"
              placeholder="Username"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <input
            v-model="teacherForm.contact_info"
            placeholder="Contact Number"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="teacherForm.password"
            type="password"
            placeholder="Password (min 8 chars)"
            required
            minlength="8"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </template>

        <template v-else>
          <input
            v-model="parentForm.full_name"
            placeholder="Full Name"
            required
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              v-model="parentForm.email"
              type="email"
              placeholder="Email Address"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              v-model="parentForm.username"
              placeholder="Username"
              required
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              v-model="parentForm.student_number"
              placeholder="Child's Student Number"
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              v-model="parentForm.relationship_type"
              placeholder="Relationship (e.g. Mother)"
              class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <input
            v-model="parentForm.password"
            type="password"
            placeholder="Password (min 8 chars)"
            required
            minlength="8"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </template>

        <p
          v-if="errorMsg"
          class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700"
        >
          {{ errorMsg }}
        </p>
        <p
          v-if="successMsg"
          class="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-700"
        >
          {{ successMsg }}
        </p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {{ submitting ? 'Submitting...' : 'Submit Registration' }}
        </button>
      </form>

      <div class="mt-5 text-center">
        <router-link to="/login" class="text-xs font-semibold text-indigo-600 hover:text-indigo-700">
          Back to Sign In
        </router-link>
      </div>
    </div>
  </div>
</template>

