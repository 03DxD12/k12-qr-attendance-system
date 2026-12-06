<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiRequest } from '@/services/api'

const status = ref('Checking backend...')
onMounted(async () => {
  try {
    const res = await apiRequest<{ status: string; app: string; timezone: string }>('/health')
    status.value = `${res.app} (${res.status}, ${res.timezone})`
  } catch (e) {
    status.value = e instanceof Error ? e.message : 'Unable to connect'
  }
})
</script>

<template>
  <main class="min-h-screen flex items-center justify-center p-6">
    <div class="max-w-md w-full bg-white rounded-xl shadow-sm border border-slate-200 p-6">
      <h1 class="text-xl font-semibold text-slate-900">K-12 QR Attendance System</h1>
      <p class="mt-2 text-sm text-slate-600">{{ status }}</p>
    </div>
  </main>
</template>

