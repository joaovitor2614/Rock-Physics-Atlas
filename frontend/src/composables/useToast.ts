import { ref } from 'vue'
import type { Toast } from '@/types/toast'

const toasts = ref<Toast[]>([])
let seq = 0

export function useToast() {
  function push(message: string, tone: Toast['tone'] = 'neutral', ms = 3200) {
    const id = ++seq
    toasts.value.push({ id, message, tone })
    setTimeout(() => dismiss(id), ms)
  }
  function dismiss(id: number) {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }
  return { toasts, push, dismiss }
}
