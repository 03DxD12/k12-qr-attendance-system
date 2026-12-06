import { defineStore } from 'pinia'
import { ref } from 'vue'
import { apiRequest } from '@/services/api'
import type { UserMe, UserRole } from '@/types'

export function getHomeRouteForRole(role: UserRole): string {
  switch (role) {
    case 'SUPER_ADMIN':
    case 'SCHOOL_ADMIN':
      return '/admin'
    case 'TEACHER':
      return '/teacher'
    case 'ATTENDANCE_PERSONNEL':
      return '/attendance'
    case 'STUDENT':
      return '/student'
    case 'PARENT_GUARDIAN':
      return '/parent'
    default:
      return '/login'
  }
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserMe | null>(null)
  const initialized = ref(false)
  const loading = ref(false)

  async function fetchMe(): Promise<UserMe | null> {
    loading.value = true
    try {
      const me = await apiRequest<UserMe>('/auth/me')
      user.value = me
      return me
    } catch {
      user.value = null
      return null
    } finally {
      initialized.value = true
      loading.value = false
    }
  }

  async function login(usernameOrEmail: string, password: string): Promise<UserMe> {
    const res = await apiRequest<{ user: UserMe }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username_or_email: usernameOrEmail, password }),
    })
    user.value = res.user
    initialized.value = true
    return res.user
  }

  async function logout(): Promise<void> {
    try {
      await apiRequest('/auth/logout', { method: 'POST' })
    } finally {
      user.value = null
    }
  }

  return { user, initialized, loading, fetchMe, login, logout }
})

