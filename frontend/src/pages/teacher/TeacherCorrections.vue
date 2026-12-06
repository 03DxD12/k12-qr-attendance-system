<script setup lang="ts">
import { onMounted, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import DashboardLayout from '@/layouts/DashboardLayout.vue'
import { apiRequest } from '@/services/api'

interface CorrectionRow {
  id: number
  student_number: string
  student_name: string
  target_type: string
  requested_status: string
  reason: string
  status: string
}

const requests = ref<CorrectionRow[]>([])

async function loadRequests() {
  requests.value = await apiRequest('/corrections/')
}

onMounted(loadRequests)

async function review(id: number, action: 'approve' | 'reject') {
  await apiRequest(`/corrections/${id}/${action}`, {
    method: 'POST',
    body: JSON.stringify({ review_notes: `Reviewed by teacher (${action})` }),
  })
  await loadRequests()
}
</script>

<template>
  <DashboardLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold text-slate-900">Attendance Correction Requests</h1>
        <p class="text-sm text-slate-500">Review student attendance correction submissions</p>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 text-sm">
            <thead class="bg-slate-50 text-left text-xs font-semibold text-slate-600">
              <tr>
                <th class="px-4 py-3">Student</th>
                <th class="px-4 py-3">Type</th>
                <th class="px-4 py-3">Requested</th>
                <th class="px-4 py-3">Reason</th>
                <th class="px-4 py-3">Status</th>
                <th class="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-if="requests.length === 0">
                <td colspan="6" class="px-4 py-6 text-center text-slate-500">No correction requests</td>
              </tr>
              <tr v-for="r in requests" :key="r.id">
                <td class="px-4 py-3 font-medium">{{ r.student_name }} ({{ r.student_number }})</td>
                <td class="px-4 py-3 text-xs">{{ r.target_type }}</td>
                <td class="px-4 py-3"><StatusBadge :status="r.requested_status" /></td>
                <td class="px-4 py-3 text-slate-600">{{ r.reason }}</td>
                <td class="px-4 py-3"><StatusBadge :status="r.status" /></td>
                <td class="px-4 py-3 text-right space-x-2">
                  <button
                    v-if="r.status === 'PENDING'"
                    type="button"
                    class="text-xs font-semibold text-emerald-600 hover:underline"
                    @click="review(r.id, 'approve')"
                  >
                    Approve
                  </button>
                  <button
                    v-if="r.status === 'PENDING'"
                    type="button"
                    class="text-xs font-semibold text-rose-600 hover:underline"
                    @click="review(r.id, 'reject')"
                  >
                    Reject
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

