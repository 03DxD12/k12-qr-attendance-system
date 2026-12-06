<script setup lang="ts">
import { QrCode, ShieldCheck, Clock, Users } from 'lucide-vue-next'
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
    error.value = e instanceof Error ? e.message : 'Unable to sign in. Check your credentials.'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-[#f7f8f5] grid grid-cols-1 lg:grid-cols-12">
    <!-- Left Institutional Panel -->
    <section class="hidden lg:flex lg:col-span-5 bg-[#141917] text-stone-100 p-10 flex-col justify-between">
      <div class="flex items-center gap-3">
        <div class="h-10 w-10 rounded-xl bg-[#0f5c4d] flex items-center justify-center text-white">
          <QrCode class="h-5 w-5" />
        </div>
        <div>
          <p class="text-base font-semibold tracking-tight text-white">K-12 Attendance System</p>
          <p class="text-xs text-stone-400">Grade 1–12 Digital Attendance Operations</p>
        </div>
      </div>

      <div class="space-y-6 max-w-md">
        <h2 class="text-3xl font-bold tracking-tight text-white leading-tight">
          Accurate gate &amp; classroom attendance in one unified ledger.
        </h2>
        <p class="text-sm text-stone-400 leading-relaxed">
          Separate daily school entrance/exit tracking from per-subject classroom attendance while maintaining a single verified student registry.
        </p>

        <ul class="space-y-4 pt-2">
          <li class="flex items-start gap-3">
            <ShieldCheck class="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <p class="text-sm font-medium text-white">Revocable QR Credentials</p>
              <p class="text-xs text-stone-400">Random non-guessable tokens with photo verification on scan.</p>
            </div>
          </li>
          <li class="flex items-start gap-3">
            <Clock class="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <p class="text-sm font-medium text-white">Policy-Driven Calculations</p>
              <p class="text-xs text-stone-400">Configurable shifts, grace periods, holidays, and Asia/Manila timestamps.</p>
            </div>
          </li>
          <li class="flex items-start gap-3">
            <Users class="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <p class="text-sm font-medium text-white">Role-Scoped Portals</p>
              <p class="text-xs text-stone-400">Dedicated views for Admins, Teachers, Gate Personnel, Students, and Parents.</p>
            </div>
          </li>
        </ul>
      </div>

      <p class="text-xs text-stone-500">Protected under institutional RBAC &amp; Data Privacy Act principles.</p>
    </section>

    <!-- Right Sign-In Form -->
    <main class="lg:col-span-7 flex items-center justify-center p-6 sm:p-10">
      <div class="w-full max-w-md bg-white rounded-2xl border border-[#e2e5dd] p-6 sm:p-8">
        <div class="lg:hidden flex items-center gap-2.5 mb-6">
          <div class="h-9 w-9 rounded-lg bg-[#0f5c4d] flex items-center justify-center text-white">
            <QrCode class="h-5 w-5" />
          </div>
          <span class="text-base font-bold text-[#141917]">K-12 Attendance System</span>
        </div>

        <h1 class="text-2xl font-bold tracking-tight text-slate-900">Sign in to your account</h1>
        <p class="text-sm text-slate-500 mt-1">Enter your school username or email address.</p>

        <form class="mt-6 space-y-4" @submit.prevent="handleSubmit">
          <div>
            <label class="block text-sm font-medium text-slate-700 mb-1.5" for="username">
              Username or Email
            </label>
            <input
              id="username"
              v-model="usernameOrEmail"
              type="text"
              required
              autocomplete="username"
              placeholder="e.g. admin or name@school.edu.ph"
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label class="block text-sm font-medium text-slate-700 mb-1.5" for="password">
              Password
            </label>
            <input
              id="password"
              v-model="password"
              type="password"
              required
              autocomplete="current-password"
              placeholder="Enter your password"
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <p
            v-if="error"
            role="alert"
            class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs font-medium text-rose-700"
          >
            {{ error }}
          </p>

          <button
            type="submit"
            :disabled="submitting"
            class="w-full rounded-lg bg-[#0f5c4d] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#0b463b] disabled:opacity-50"
          >
            {{ submitting ? 'Signing in...' : 'Sign In' }}
          </button>
        </form>

        <div class="mt-6 pt-5 border-t border-slate-100 text-center space-y-2">
          <p class="text-xs text-[#525c57]">
            New student, teacher, or guardian?
            <router-link to="/register" class="font-semibold text-[#0f5c4d] hover:text-[#0b463b]">
              Create an account
            </router-link>
          </p>
          <p class="text-xs">
            <router-link to="/" class="text-[#525c57] hover:text-[#141917]">
              Back to Home &amp; Gate Scanner
            </router-link>
          </p>
        </div>
      </div>
    </main>
  </div>
</template>
