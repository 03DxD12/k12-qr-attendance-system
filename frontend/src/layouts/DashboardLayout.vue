<script setup lang="ts">
import {
  Bell,
  BookOpen,
  CalendarClock,
  ClipboardCheck,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  Menu,
  QrCode,
  ScanLine,
  ShieldCheck,
  Users,
  Wifi,
  WifiOff,
  X,
} from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { apiRequest, IS_STATIC_PREVIEW } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

interface NotificationItem {
  id: number
  title: string
  message: string
  delivery_status: string
  created_at: string
  read_at: string | null
}

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const mobileOpen = ref(false)
const notifOpen = ref(false)
const notifications = ref<NotificationItem[]>([])
const online = ref(navigator.onLine)

function updateOnline() {
  online.value = navigator.onLine
}

async function loadNotifications() {
  if (!auth.user || !navigator.onLine) return
  try {
    notifications.value = await apiRequest<NotificationItem[]>('/notifications/')
  } catch {
    // ignore transient fetch errors
  }
}

async function markRead(id: number) {
  try {
    await apiRequest(`/notifications/${id}/read`, { method: 'PATCH' })
    const item = notifications.value.find((n) => n.id === id)
    if (item) item.delivery_status = 'READ'
  } catch {
    // ignore
  }
}

const unreadCount = computed(
  () => notifications.value.filter((n) => n.delivery_status !== 'READ').length
)

onMounted(() => {
  window.addEventListener('online', updateOnline)
  window.addEventListener('offline', updateOnline)
  loadNotifications()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', updateOnline)
  window.removeEventListener('offline', updateOnline)
})

interface NavItem {
  label: string
  to: string
  icon: unknown
}

const navItems = computed<NavItem[]>(() => {
  const role = auth.user?.role
  if (role === 'SUPER_ADMIN' || role === 'SCHOOL_ADMIN') {
    return [
      { label: 'Overview', to: '/admin', icon: LayoutDashboard },
      { label: 'Users & Approvals', to: '/admin/users', icon: Users },
      { label: 'School & Enrollment', to: '/admin/school', icon: BookOpen },
      { label: 'Schedules & Policies', to: '/admin/schedules', icon: CalendarClock },
      { label: 'Gate Scanner', to: '/attendance', icon: ScanLine },
      { label: 'Reports & Audits', to: '/admin/reports', icon: FileBarChart2 },
    ]
  }
  if (role === 'TEACHER') {
    return [
      { label: 'Overview', to: '/teacher', icon: LayoutDashboard },
      { label: 'Classroom Attendance', to: '/teacher/classroom', icon: ClipboardCheck },
      { label: 'Correction Requests', to: '/teacher/corrections', icon: ShieldCheck },
    ]
  }
  if (role === 'ATTENDANCE_PERSONNEL') {
    return [{ label: 'School Gate Scanner', to: '/attendance', icon: ScanLine }]
  }
  if (role === 'STUDENT') {
    return [{ label: 'My Portal & QR ID', to: '/student', icon: QrCode }]
  }
  if (role === 'PARENT_GUARDIAN') {
    return [{ label: 'Parent Portal', to: '/parent', icon: Users }]
  }
  return []
})

const currentNavLabel = computed(() => {
  const match = navItems.value.find((i) => i.to === route.path)
  return match ? match.label : 'Dashboard'
})

const todayFormatted = computed(() =>
  new Intl.DateTimeFormat('en-PH', {
    timeZone: 'Asia/Manila',
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  }).format(new Date())
)

async function handleLogout() {
  await auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="min-h-screen bg-[#f8fafc] flex flex-col lg:flex-row">
    <!-- Sidebar -->
    <aside
      aria-label="Primary Navigation"
      :class="[
        'fixed inset-y-0 left-0 z-40 w-64 bg-slate-950 text-slate-100 flex flex-col border-r border-slate-800/80 transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 shrink-0',
        mobileOpen ? 'translate-x-0' : '-translate-x-full',
      ]"
    >
      <div class="flex items-center justify-between px-5 py-4 border-b border-slate-800/80">
        <div class="flex items-center gap-2.5">
          <div class="h-8 w-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white">
            <QrCode class="h-4 w-4" />
          </div>
          <div>
            <p class="text-sm font-semibold tracking-tight text-white leading-none">K-12 Attendance</p>
            <p class="text-[11px] text-slate-400 mt-1">QR Operations Platform</p>
          </div>
        </div>
        <button
          type="button"
          aria-label="Close navigation menu"
          class="lg:hidden rounded-md p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          @click="mobileOpen = false"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <nav class="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          :aria-current="route.path === item.to ? 'page' : undefined"
          class="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors"
          :class="
            route.path === item.to
              ? 'bg-indigo-600 text-white'
              : 'text-slate-300 hover:bg-slate-900 hover:text-white'
          "
          @click="mobileOpen = false"
        >
          <component :is="item.icon" class="h-4 w-4 shrink-0" />
          <span class="truncate">{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="border-t border-slate-800/80 p-4 space-y-3">
        <div class="flex items-center justify-between text-xs">
          <span class="text-slate-400">Network</span>
          <span
            class="inline-flex items-center gap-1.5 font-medium"
            :class="online ? 'text-emerald-400' : 'text-amber-400'"
          >
            <Wifi v-if="online" class="h-3.5 w-3.5" />
            <WifiOff v-else class="h-3.5 w-3.5" />
            {{ online ? 'Online' : 'Offline Mode' }}
          </span>
        </div>

        <div class="rounded-lg bg-slate-900 border border-slate-800 p-2.5">
          <p class="text-xs font-medium text-white truncate">
            {{ auth.user?.full_name || auth.user?.username }}
          </p>
          <p class="text-[11px] text-slate-400 truncate mt-0.5">
            {{ auth.user?.role.replace(/_/g, ' ') }}
          </p>
        </div>

        <button
          type="button"
          class="w-full flex items-center justify-center gap-2 rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800 transition-colors"
          @click="handleLogout"
        >
          <LogOut class="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </aside>

    <!-- Mobile Backdrop -->
    <div
      v-if="mobileOpen"
      class="fixed inset-0 z-30 bg-slate-950/60 lg:hidden"
      @click="mobileOpen = false"
    />

    <!-- Right Content Shell -->
    <div class="flex-1 min-w-0 flex flex-col">
      <header class="sticky top-0 z-20 bg-white/95 backdrop-blur-xs border-b border-slate-200 px-4 sm:px-6 lg:px-8 h-14 flex items-center justify-between gap-4">
        <div class="flex items-center gap-3 min-w-0">
          <button
            type="button"
            aria-label="Open navigation menu"
            class="lg:hidden rounded-lg border border-slate-200 p-1.5 text-slate-700 hover:bg-slate-50"
            @click="mobileOpen = true"
          >
            <Menu class="h-5 w-5" />
          </button>
          <span class="text-sm font-semibold text-slate-800 truncate">{{ currentNavLabel }}</span>
        </div>

        <div class="flex items-center gap-4">
          <span class="hidden sm:inline text-xs text-slate-500 tabular-nums">
            {{ todayFormatted }} · Asia/Manila
          </span>

          <div class="relative">
            <button
              type="button"
              aria-label="Notifications"
              class="relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 hover:text-slate-900"
              @click="notifOpen = !notifOpen"
            >
              <Bell class="h-4 w-4" />
              <span
                v-if="unreadCount > 0"
                class="absolute -top-1 -right-1 h-4 min-w-4 px-1 rounded-full bg-indigo-600 text-[10px] font-bold text-white flex items-center justify-center tabular-nums"
              >
                {{ unreadCount }}
              </span>
            </button>

            <div
              v-if="notifOpen"
              class="absolute right-0 mt-2 w-80 rounded-xl bg-white border border-slate-200 shadow-lg z-50 overflow-hidden"
            >
              <div class="px-4 py-2.5 border-b border-slate-100 flex items-center justify-between">
                <span class="text-xs font-semibold text-slate-800">Notifications</span>
                <button
                  type="button"
                  class="text-[11px] text-slate-500 hover:text-slate-800"
                  @click="notifOpen = false"
                >
                  Close
                </button>
              </div>
              <div class="max-h-72 overflow-y-auto divide-y divide-slate-100">
                <p v-if="notifications.length === 0" class="p-4 text-xs text-slate-500 text-center">
                  No notifications yet.
                </p>
                <div
                  v-for="n in notifications"
                  :key="n.id"
                  class="p-3 text-xs space-y-1 hover:bg-slate-50"
                  :class="n.delivery_status !== 'READ' ? 'bg-indigo-50/40' : ''"
                >
                  <div class="flex items-center justify-between gap-2">
                    <span class="font-semibold text-slate-900">{{ n.title }}</span>
                    <button
                      v-if="n.delivery_status !== 'READ'"
                      type="button"
                      class="text-[11px] font-medium text-indigo-600 hover:underline"
                      @click="markRead(n.id)"
                    >
                      Mark read
                    </button>
                  </div>
                  <p class="text-slate-600 leading-relaxed">{{ n.message }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </header>

      <main class="flex-1 p-4 sm:p-6 lg:p-8">
        <div
          v-if="IS_STATIC_PREVIEW"
          class="max-w-7xl mx-auto mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800"
        >
          <strong>GitHub Pages Static Preview (Demo Mode):</strong> Running with sample data. For live database &amp; API operations, run locally or set <code>VITE_API_BASE_URL</code>.
        </div>
        <div class="max-w-7xl mx-auto">
          <slot />
        </div>
      </main>
    </div>
  </div>
</template>
