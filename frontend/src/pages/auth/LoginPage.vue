<script setup lang="ts">
import { QrCode } from 'lucide-vue-next'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { getHomeRouteForRole, useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const usernameOrEmail = ref('')
const password = ref('')
const error = ref<string | null>(null)
const submitting = ref(false)

async function handleSubmit() {
  error.value = null
  submitting.value = true
  try {
    const user = await auth.login(usernameOrEmail.value, password.value)
    router.push(getHomeRouteForRole(user.role))
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Login failed'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-slate-100 flex items-center justify-center p-4">
    <div class="w-full max-w-md bg-white rounded-2xl shadow-sm border border-slate-200 p-6 sm:p-8">
      <div class="flex items-center gap-3 mb-6">
        <div class="h-10 w-10 rounded-xl bg-indigo-600 flex items-center justify-center text-white">
          <QrCode class="h-5 w-5" />
        </div>
        <div>
          <h1 class="text-lg font-bold text-slate-900">K-12 Attendance System</h1>
          <p class="text-xs text-slate-500">Sign in to access your school portal</p>
        </div>
      </div>

      <form class="space-y-4" @submit.prevent="handleSubmit">
        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1" for="username">
            Username or Email
          </label>
          <input
            id="username"
            v-model="usernameOrEmail"
            type="text"
            required
            autocomplete="username"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1" for="password">
            Password
          </label>
          <input
            id="password"
            v-model="password"
            type="password"
            required
            autocomplete="current-password"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>

        <p
          v-if="error"
          class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700"
        >
          {{ error }}
        </p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {{ submitting ? 'Signing in...' : 'Sign In' }}
        </button>
      </form>

      <div class="mt-6 pt-5 border-t border-slate-200 text-center">
        <p class="text-xs text-slate-600">
          Need an account?
          <router-link to="/register" class="font-semibold text-indigo-600 hover:text-indigo-700">
            Register as Student, Teacher, or Parent
          </router-link>
        </p>
      </div>
    </div>
  </div>
</template>

