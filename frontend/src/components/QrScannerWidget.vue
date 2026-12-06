<script setup lang="ts">
import { Html5Qrcode } from 'html5-qrcode'
import { Camera, CameraOff, Keyboard } from 'lucide-vue-next'
import { onBeforeUnmount, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    disabled?: boolean
    placeholder?: string
  }>(),
  {
    disabled: false,
    placeholder: 'Paste or type QR token / URL (fallback)',
  }
)

const emit = defineEmits<{
  scan: [payload: string]
}>()

const readerId = `qr-reader-${Math.random().toString(36).slice(2, 9)}`
const cameraActive = ref(false)
const cameraError = ref<string | null>(null)
const manualInput = ref('')
let scanner: Html5Qrcode | null = null
let lastScanned = ''
let lastScanTime = 0

function playBeep() {
  try {
    const ctx = new AudioContext()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = 'sine'
    osc.frequency.value = 880
    gain.gain.value = 0.08
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.1)
  } catch {
    // ignore audio errors
  }
}

async function startCamera() {
  cameraError.value = null
  try {
    scanner = new Html5Qrcode(readerId)
    await scanner.start(
      { facingMode: 'environment' },
      { fps: 10, qrbox: { width: 220, height: 220 } },
      (decodedText) => {
        const now = Date.now()
        if (decodedText === lastScanned && now - lastScanTime < 2500) {
          return
        }
        lastScanned = decodedText
        lastScanTime = now
        playBeep()
        emit('scan', decodedText)
      },
      () => {}
    )
    cameraActive.value = true
  } catch (err) {
    cameraError.value =
      err instanceof Error ? err.message : 'Unable to start camera. Use manual input below.'
    cameraActive.value = false
  }
}

async function stopCamera() {
  if (scanner && cameraActive.value) {
    try {
      await scanner.stop()
      await scanner.clear()
    } catch {
      // ignore
    }
  }
  cameraActive.value = false
}

function submitManual() {
  const val = manualInput.value.trim()
  if (!val || props.disabled) return
  emit('scan', val)
  manualInput.value = ''
}

onBeforeUnmount(() => {
  stopCamera()
})
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <button
          v-if="!cameraActive"
          type="button"
          :disabled="disabled"
          class="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          @click="startCamera"
        >
          <Camera class="h-4 w-4" />
          Activate Camera Scanner
        </button>
        <button
          v-else
          type="button"
          class="inline-flex items-center gap-2 rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-700"
          @click="stopCamera"
        >
          <CameraOff class="h-4 w-4" />
          Stop Camera
        </button>
      </div>
      <span class="text-xs text-slate-500">2.5s duplicate-read cooldown enabled</span>
    </div>

    <div
      :id="readerId"
      class="w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-900/5 min-h-[220px] flex items-center justify-center"
    >
      <p v-if="!cameraActive" class="text-sm text-slate-500 p-6 text-center">
        Camera preview inactive. Click "Activate Camera Scanner" or use the accessible manual input below.
      </p>
    </div>

    <p v-if="cameraError" class="rounded-lg bg-amber-50 p-3 text-xs text-amber-800 border border-amber-200">
      {{ cameraError }}
    </p>

    <form class="flex gap-2" @submit.prevent="submitManual">
      <div class="relative flex-1">
        <Keyboard class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input
          v-model="manualInput"
          type="text"
          :placeholder="placeholder"
          :disabled="disabled"
          class="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
        />
      </div>
      <button
        type="submit"
        :disabled="disabled || !manualInput.trim()"
        class="rounded-lg bg-slate-800 px-4 py-2 text-sm font-medium text-white hover:bg-slate-900 disabled:opacity-50"
      >
        Submit
      </button>
    </form>
  </div>
</template>

