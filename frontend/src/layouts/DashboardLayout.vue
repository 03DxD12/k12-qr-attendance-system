<script setup lang="ts">
import {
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
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const mobileOpen = ref(false)
const online = ref(navigator.onLine)

function updateOnline() {
  online.value = navigator.onLine
}

onMounted(() => {
  window.addEventListener('online', updateOnline)
  window.addEventListener('offline', updateOnline)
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

async function handleLogout() {
  await auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="min-h-screen bg-slate-50 flex flex-col lg:flex-row">
    <!-- Mobile top bar -->
    <header class="lg:hidden flex items-center justify-between bg-slate-900 text-white px-4 py-3">
      <div class="flex items-center gap-2 font-semibold text-sm">
        <QrCode class="h-5 w-5 text-indigo-400" />
        <span>K-12 Attendance</span>
      </div>
      <button
        type="button"
        aria-label="Toggle navigation menu"
        class="rounded-md p-1.5 hover:bg-slate-800"
        @click="mobileOpen = !mobileOpen"
      >
        <X v-if="mobileOpen" class="h-5 w-5" />
        <Menu v-else class="h-5 w-5" />
      </button>
    </header>

    <!-- Sidebar -->
    <aside
      :class="[
        'fixed inset-y-0 left-0 z-40 w-64 bg-slate-900 text-slate-100 flex flex-col transition-transform lg:static lg:translate-x-0',
        mobileOpen ? 'translate-x-0' : '-translate-x-full',
      ]"
    >
      <div class="hidden lg:flex items-center gap-2.5 px-5 py-5 border-b border-slate-800">
        <QrCode class="h-6 w-6 text-indigo-400" />
        <div>
          <p class="text-sm font-semibold leading-tight">K-12 Attendance</p>
          <p class="text-[11px] text-slate-400">QR Management Platform</p>
        </div>
      </div>

      <nav class="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors"
          :class="
            route.path === item.to
              ? 'bg-indigo-600 text-white'
              : 'text-slate-300 hover:bg-slate-800 hover:text-white'
          "
          @click="mobileOpen = false"
        >
          <component :is="item.icon" class="h-4 w-4 shrink-0" />
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="border-t border-slate-800 p-4 space-y-3">
        <div class="flex items-center justify-between text-xs">
          <span class="text-slate-400">Connectivity</span>
          <span
            class="inline-flex items-center gap-1 font-medium"
            :class="online ? 'text-emerald-400' : 'text-amber-400'"
          >
            <Wifi v-if="online" class="h-3.5 w-3.5" />
            <WifiOff v-else class="h-3.5 w-3.5" />
            {{ online ? 'Online' : 'Offline' }}
          </span>
        </div>

        <div class="rounded-lg bg-slate-800/70 p-2.5">
          <p class="text-xs font-medium text-white truncate">
            {{ auth.user?.full_name || auth.user?.username }}
          </p>
          <p class="text-[11px] text-slate-400 truncate">
            {{ auth.user?.role.replace(/_/g, ' ') }}
          </p>
        </div>

        <button
          type="button"
          class="w-full flex items-center justify-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          @click="handleLogout"
        >
          <LogOut class="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </aside>

    <!-- Backdrop for mobile -->
    <div
      v-if="mobileOpen"
      class="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
      @click="mobileOpen = false"
    />

    <!-- Main content -->
    <main class="flex-1 min-w-0 p-4 sm:p-6 lg:p-8">
      <div class="max-w-7xl mx-auto">
        <slot />
      </div>
    </main>
  </div>
</template>

