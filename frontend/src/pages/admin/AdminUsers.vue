<script setup lang="ts">
import { onMounted, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

interface UserRow {
  id: number
  username: string
  email: string
  role: string
  status: string
  full_name?: string
}

interface ParentLinkRow {
  id: number
  student_number: string
  student_name: string
  guardian_name: string
  relationship_type: string
  verification_status: string
}

const users = ref<UserRow[]>([])
const parentLinks = ref<ParentLinkRow[]>([])
const msg = ref<string | null>(null)
const err = ref<string | null>(null)

const newUser = ref({
  username: '',
  email: '',
  password: '',
  role: 'ATTENDANCE_PERSONNEL',
  full_name: '',
  employee_number: '',
  student_number: '',
})

async function loadData() {
  users.value = await apiRequest('/admin/users')
  parentLinks.value = await apiRequest('/admin/parent-links')
}

onMounted(loadData)

async function createUser() {
  err.value = null
  msg.value = null
  try {
    await apiRequest('/admin/users', { method: 'POST', body: JSON.stringify(newUser.value) })
    msg.value = 'User created successfully'
    newUser.value = {
      username: '',
      email: '',
      password: '',
      role: 'ATTENDANCE_PERSONNEL',
      full_name: '',
      employee_number: '',
      student_number: '',
    }
    await loadData()
  } catch (e) {
    err.value = e instanceof Error ? e.message : 'Failed to create user'
  }
}

async function transitionUser(id: number, action: 'approve' | 'reject' | 'suspend' | 'reactivate') {
  err.value = null
  await apiRequest(`/admin/users/${id}/${action}`, { method: 'POST' })
  await loadData()
}

async function verifyParentLink(id: number) {
  await apiRequest(`/admin/parent-links/${id}/verify`, { method: 'POST' })
  await loadData()
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Users & Account Approvals</h1>
        <p class="text-sm text-slate-500">Manage administrators, teachers, gate personnel, students, and guardians</p>
      </div>

      <p v-if="msg" class="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{{ msg }}</p>
      <p v-if="err" class="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{{ err }}</p>

      <form class="bg-white rounded-xl border border-slate-200 p-5 space-y-4" @submit.prevent="createUser">
        <h2 class="text-base font-semibold text-slate-900">Provision New Account</h2>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            v-model="newUser.full_name"
            placeholder="Full Name"
            required
            class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="newUser.username"
            placeholder="Username"
            required
            class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="newUser.email"
            type="email"
            placeholder="Email"
            required
            class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select v-model="newUser.role" class="rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <option value="SCHOOL_ADMIN">School Admin</option>
            <option value="TEACHER">Teacher</option>
            <option value="ATTENDANCE_PERSONNEL">Attendance Personnel</option>
            <option value="STUDENT">Student</option>
            <option value="PARENT_GUARDIAN">Parent / Guardian</option>
          </select>
          <input
            v-model="newUser.password"
            type="password"
            placeholder="Password (min 8 chars)"
            required
            minlength="8"
            class="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Create User
          </button>
        </div>
      </form>

      <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-200">
          <h2 class="text-base font-semibold text-slate-900">All System Accounts</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-sm">
            <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-3">User</th>
                <th class="px-4 py-3">Email</th>
                <th class="px-4 py-3">Role</th>
                <th class="px-4 py-3">Status</th>
                <th class="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="u in users" :key="u.id">
                <td class="px-4 py-3">
                  <div class="font-medium text-slate-900">{{ u.full_name || u.username }}</div>
                  <div class="text-xs text-slate-500">@{{ u.username }}</div>
                </td>
                <td class="px-4 py-3 text-slate-600">{{ u.email }}</td>
                <td class="px-4 py-3 text-xs font-medium text-slate-700">{{ u.role }}</td>
                <td class="px-4 py-3"><StatusBadge :status="u.status" /></td>
                <td class="px-4 py-3 text-right space-x-2">
                  <button
                    v-if="u.status === 'PENDING'"
                    type="button"
                    class="text-xs font-semibold text-emerald-600 hover:underline"
                    @click="transitionUser(u.id, 'approve')"
                  >
                    Approve
                  </button>
                  <button
                    v-if="u.status === 'PENDING'"
                    type="button"
                    class="text-xs font-semibold text-rose-600 hover:underline"
                    @click="transitionUser(u.id, 'reject')"
                  >
                    Reject
                  </button>
                  <button
                    v-if="u.status === 'ACTIVE'"
                    type="button"
                    class="text-xs font-semibold text-amber-600 hover:underline"
                    @click="transitionUser(u.id, 'suspend')"
                  >
                    Suspend
                  </button>
                  <button
                    v-if="u.status === 'SUSPENDED'"
                    type="button"
                    class="text-xs font-semibold text-indigo-600 hover:underline"
                    @click="transitionUser(u.id, 'reactivate')"
                  >
                    Reactivate
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="parentLinks.length > 0" class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-200">
          <h2 class="text-base font-semibold text-slate-900">Parent-Student Relationship Verifications</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-sm">
            <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-3">Guardian</th>
                <th class="px-4 py-3">Student</th>
                <th class="px-4 py-3">Relationship</th>
                <th class="px-4 py-3">Status</th>
                <th class="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="l in parentLinks" :key="l.id">
                <td class="px-4 py-3 font-medium">{{ l.guardian_name }}</td>
                <td class="px-4 py-3">{{ l.student_name }} ({{ l.student_number }})</td>
                <td class="px-4 py-3">{{ l.relationship_type }}</td>
                <td class="px-4 py-3"><StatusBadge :status="l.verification_status" /></td>
                <td class="px-4 py-3 text-right">
                  <button
                    v-if="l.verification_status === 'PENDING'"
                    type="button"
                    class="text-xs font-semibold text-emerald-600 hover:underline"
                    @click="verifyParentLink(l.id)"
                  >
                    Verify Link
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

