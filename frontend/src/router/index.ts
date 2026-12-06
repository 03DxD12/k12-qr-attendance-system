import { createRouter, createWebHashHistory, createWebHistory } from 'vue-router'
import { getHomeRouteForRole, useAuthStore } from '@/stores/auth'
import type { UserRole } from '@/types'

const history =
  import.meta.env.VITE_GITHUB_PAGES === 'true'
    ? createWebHashHistory()
    : createWebHistory()

const router = createRouter({
  history,
  routes: [
    { path: '/', redirect: '/login' },
    {
      path: '/login',
      component: () => import('@/pages/auth/LoginPage.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/register',
      component: () => import('@/pages/auth/RegisterPage.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/admin',
      component: () => import('@/pages/admin/AdminOverview.vue'),
      meta: { roles: ['SUPER_ADMIN', 'SCHOOL_ADMIN'] as UserRole[] },
    },
    {
      path: '/admin/users',
      component: () => import('@/pages/admin/AdminUsers.vue'),
      meta: { roles: ['SUPER_ADMIN', 'SCHOOL_ADMIN'] as UserRole[] },
    },
    {
      path: '/admin/school',
      component: () => import('@/pages/admin/AdminSchool.vue'),
      meta: { roles: ['SUPER_ADMIN', 'SCHOOL_ADMIN'] as UserRole[] },
    },
    {
      path: '/admin/schedules',
      component: () => import('@/pages/admin/AdminSchedules.vue'),
      meta: { roles: ['SUPER_ADMIN', 'SCHOOL_ADMIN'] as UserRole[] },
    },
    {
      path: '/admin/reports',
      component: () => import('@/pages/admin/AdminReports.vue'),
      meta: { roles: ['SUPER_ADMIN', 'SCHOOL_ADMIN'] as UserRole[] },
    },
    {
      path: '/teacher',
      component: () => import('@/pages/teacher/TeacherOverview.vue'),
      meta: { roles: ['TEACHER'] as UserRole[] },
    },
    {
      path: '/teacher/classroom',
      component: () => import('@/pages/teacher/TeacherClassroom.vue'),
      meta: { roles: ['TEACHER'] as UserRole[] },
    },
    {
      path: '/teacher/corrections',
      component: () => import('@/pages/teacher/TeacherCorrections.vue'),
      meta: { roles: ['TEACHER'] as UserRole[] },
    },
    {
      path: '/attendance',
      component: () => import('@/pages/attendance/GateScannerPage.vue'),
      meta: { roles: ['SUPER_ADMIN', 'SCHOOL_ADMIN', 'ATTENDANCE_PERSONNEL'] as UserRole[] },
    },
    {
      path: '/student',
      component: () => import('@/pages/student/StudentDashboard.vue'),
      meta: { roles: ['STUDENT'] as UserRole[] },
    },
    {
      path: '/parent',
      component: () => import('@/pages/parent/ParentDashboard.vue'),
      meta: { roles: ['PARENT_GUARDIAN'] as UserRole[] },
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/login',
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.initialized) {
    await auth.fetchMe()
  }

  const allowedRoles = to.meta.roles as UserRole[] | undefined
  if (allowedRoles) {
    if (!auth.user) {
      return '/login'
    }
    if (!allowedRoles.includes(auth.user.role)) {
      return getHomeRouteForRole(auth.user.role)
    }
  }

  if (to.meta.guestOnly && auth.user) {
    return getHomeRouteForRole(auth.user.role)
  }

  return true
})

export default router

