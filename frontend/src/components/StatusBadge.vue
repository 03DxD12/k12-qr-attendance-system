<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ status: string }>()

const badgeClass = computed(() => {
  switch (props.status) {
    case 'PRESENT':
    case 'ACTIVE':
    case 'APPROVED':
    case 'VERIFIED':
    case 'OPEN':
      return 'bg-emerald-50 text-emerald-700 ring-emerald-600/20'
    case 'LATE':
    case 'PENDING':
    case 'PENDING_VERIFICATION':
    case 'HALF_DAY':
      return 'bg-amber-50 text-amber-700 ring-amber-600/20'
    case 'ABSENT':
    case 'SUSPENDED':
    case 'REJECTED':
    case 'REVOKED':
      return 'bg-rose-50 text-rose-700 ring-rose-600/20'
    case 'EXCUSED':
    case 'EARLY_DEPARTURE':
      return 'bg-sky-50 text-sky-700 ring-sky-600/20'
    default:
      return 'bg-slate-100 text-slate-700 ring-slate-500/20'
  }
})
</script>

<template>
  <span
    class="inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset"
    :class="badgeClass"
  >
    {{ status.replace(/_/g, ' ') }}
  </span>
</template>

