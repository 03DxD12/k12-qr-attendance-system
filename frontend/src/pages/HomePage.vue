<script setup lang="ts">
import { ArrowRight, KeyRound, QrCode, ShieldCheck, UserCheck } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import QrScannerWidget from '@/components/QrScannerWidget.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { apiRequest } from '@/services/api'
import { getHomeRouteForRole, useAuthStore } from '@/stores/auth'

interface ScanResult {
  student_id: number
  student_number: string
  full_name: string
  grade_level?: string
  section?: string
  has_photo: boolean
  event_type: string
  server_timestamp: string
  calculated_status: string
}

const auth = useAuthStore()
const mode = ref<'TIME_IN' | 'TIME_OUT'>('TIME_IN')
const deviceToken = ref(localStorage.getItem('k12_kiosk_device_token') || '')
const showDeviceInput = ref(false)
const scanResult = ref<ScanResult | null>(null)
const scanError = ref<string | null>(null)

const dashboardRoute = computed(() =>
  auth.user ? getHomeRouteForRole(auth.user.role) : '/login'
)

const todayLabel = computed(() =>
  new Intl.DateTimeFormat('en-PH', {
    timeZone: 'Asia/Manila',
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  }).format(new Date())
)

function saveDeviceToken() {
  localStorage.setItem('k12_kiosk_device_token', deviceToken.value.trim())
  showDeviceInput.value = false
}

async function handleScan(payload: string) {
  scanError.value = null
  try {
    const headers: Record<string, string> = {}
    if (deviceToken.value.trim()) {
      headers['X-Device-Token'] = deviceToken.value.trim()
    }
    scanResult.value = await apiRequest<ScanResult>('/gate-attendance/scan', {
      method: 'POST',
      headers,
      body: JSON.stringify({ qr_payload: payload, event_type: mode.value }),
    })
  } catch (e) {
    scanError.value = e instanceof Error ? e.message : 'Unable to process QR scan'
  }
}
</script>

<template>
  <div class="min-h-screen bg-[#f7f8f5] text-[#141917] flex flex-col">
    <!-- Top Navigation -->
    <header class="bg-white border-b border-[#e2e5dd]">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <div class="flex items-center gap-2.5">
          <div class="h-9 w-9 rounded-lg bg-[#0f5c4d] flex items-center justify-center text-white">
            <QrCode class="h-5 w-5" />
          </div>
          <div>
            <p class="text-sm font-bold tracking-tight leading-none">K-12 Attendance System</p>
            <p class="text-[11px] text-[#525c57] mt-0.5 tabular-nums">{{ todayLabel }}</p>
          </div>
        </div>

        <nav aria-label="Home Navigation" class="flex items-center gap-2.5">
          <template v-if="auth.user">
            <router-link
              :to="dashboardRoute"
              class="inline-flex items-center gap-1.5 rounded-lg bg-[#0f5c4d] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0b463b]"
            >
              Go to Dashboard
              <ArrowRight class="h-3.5 w-3.5" />
            </router-link>
          </template>
          <template v-else>
            <router-link
              to="/register"
              class="rounded-lg border border-[#e2e5dd] bg-white px-3.5 py-2 text-xs font-semibold text-[#141917] hover:bg-stone-50"
            >
              Register
            </router-link>
            <router-link
              to="/login"
              class="rounded-lg bg-[#0f5c4d] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0b463b]"
            >
              Sign In
            </router-link>
          </template>
        </nav>
      </div>
    </header>

    <!-- Main Content -->
    <main class="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 lg:py-12">
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <!-- Left Overview -->
        <section class="lg:col-span-5 space-y-6">
          <div class="space-y-3">
            <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-[#141917] leading-tight">
              School Gate &amp; Classroom QR Attendance
            </h1>
            <p class="text-sm sm:text-base text-[#525c57] leading-relaxed">
              Digitized Grade 1–12 attendance operations with revocable student QR credentials, separate school entrance/exit tracking, and per-subject classroom verification.
            </p>
          </div>

          <div class="bg-white rounded-xl border border-[#e2e5dd] divide-y divide-[#e2e5dd]">
            <div class="p-4 flex items-start gap-3">
              <ShieldCheck class="h-5 w-5 text-[#0f5c4d] shrink-0 mt-0.5" />
              <div>
                <h2 class="text-sm font-semibold text-[#141917]">Daily School Gate Attendance</h2>
                <p class="text-xs text-[#525c57] mt-0.5">
                  Records Time-In, Time-Out, Temporary Departure, and Re-entry using configurable school shifts and grace periods.
                </p>
              </div>
            </div>
            <div class="p-4 flex items-start gap-3">
              <QrCode class="h-5 w-5 text-[#0f5c4d] shrink-0 mt-0.5" />
              <div>
                <h2 class="text-sm font-semibold text-[#141917]">Independent Classroom Sessions</h2>
                <p class="text-xs text-[#525c57] mt-0.5">
                  Teachers open subject-specific sessions and verify enrolled students without mixing gate records.
                </p>
              </div>
            </div>
          </div>

          <div class="flex flex-wrap gap-3">
            <router-link
              to="/login"
              class="inline-flex items-center gap-2 rounded-lg bg-[#141917] px-4 py-2.5 text-xs font-semibold text-white hover:bg-stone-800"
            >
              Portal Sign In
              <ArrowRight class="h-3.5 w-3.5" />
            </router-link>
            <router-link
              to="/register"
              class="rounded-lg border border-[#e2e5dd] bg-white px-4 py-2.5 text-xs font-semibold text-[#141917] hover:bg-stone-50"
            >
              Student / Teacher / Parent Registration
            </router-link>
          </div>
        </section>

        <!-- Right Quick QR Scanner Kiosk -->
        <section class="lg:col-span-7 bg-white rounded-2xl border border-[#e2e5dd] p-5 sm:p-6 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="text-lg font-bold text-[#141917]">Gate QR Scanner</h2>
              <p class="text-xs text-[#525c57]">
                Scan a student QR code as Gate Personnel or with an Authorized Kiosk Device Token.
              </p>
            </div>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 rounded-lg border border-[#e2e5dd] px-3 py-1.5 text-xs font-medium text-[#525c57] hover:text-[#141917]"
              @click="showDeviceInput = !showDeviceInput"
            >
              <KeyRound class="h-3.5 w-3.5" />
              {{ deviceToken ? 'Device Token Set' : 'Device Token' }}
            </button>
          </div>

          <form
            v-if="showDeviceInput"
            class="flex gap-2 rounded-lg bg-[#f7f8f5] border border-[#e2e5dd] p-3"
            @submit.prevent="saveDeviceToken"
          >
            <input
              v-model="deviceToken"
              type="password"
              placeholder="Paste Authorized Device Token (X-Device-Token)"
              class="flex-1 rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-xs"
            />
            <button
              type="submit"
              class="rounded-lg bg-[#0f5c4d] px-3 py-1.5 text-xs font-semibold text-white"
            >
              Save
            </button>
          </form>

          <div class="grid grid-cols-2 gap-2">
            <button
              type="button"
              class="rounded-xl border py-2.5 text-sm font-semibold"
              :class="
                mode === 'TIME_IN'
                  ? 'bg-[#0f5c4d] text-white border-[#0f5c4d]'
                  : 'bg-white text-[#141917] border-[#e2e5dd]'
              "
              @click="mode = 'TIME_IN'"
            >
              TIME IN
            </button>
            <button
              type="button"
              class="rounded-xl border py-2.5 text-sm font-semibold"
              :class="
                mode === 'TIME_OUT'
                  ? 'bg-[#141917] text-white border-[#141917]'
                  : 'bg-white text-[#141917] border-[#e2e5dd]'
              "
              @click="mode = 'TIME_OUT'"
            >
              TIME OUT
            </button>
          </div>

          <QrScannerWidget @scan="handleScan" />

          <p
            v-if="scanError"
            role="alert"
            class="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs font-medium text-rose-700"
          >
            {{ scanError }}
          </p>

          <div
            v-if="scanResult"
            class="rounded-xl bg-[#f7f8f5] border border-[#e2e5dd] p-4 flex items-center gap-4"
          >
            <div class="h-14 w-14 rounded-lg bg-white border border-[#e2e5dd] flex items-center justify-center shrink-0">
              <UserCheck class="h-6 w-6 text-[#0f5c4d]" />
            </div>
            <div class="min-w-0 flex-1">
              <p class="text-sm font-bold text-[#141917] truncate">{{ scanResult.full_name }}</p>
              <p class="text-xs font-mono text-[#525c57] tabular-nums">
                {{ scanResult.student_number }} · {{ scanResult.grade_level }} {{ scanResult.section }}
              </p>
            </div>
            <StatusBadge :status="scanResult.calculated_status" />
          </div>
        </section>
      </div>
    </main>
  </div>
</template>

