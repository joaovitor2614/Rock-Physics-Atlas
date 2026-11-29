/** Avisos temporários (ver composables/useToast.ts). */
export interface Toast {
  id: number
  message: string
  tone: 'neutral' | 'ok' | 'error'
}
