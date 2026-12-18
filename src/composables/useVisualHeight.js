import { onBeforeUnmount, onMounted } from 'vue'

/** Bind the live visual viewport height to `--visual-height` on a workspace element. */
export function useVisualHeight(elRef) {
  const apply = () => {
    const el = elRef.value
    if (!el) return
    const height = window.visualViewport?.height ?? window.innerHeight
    el.style.setProperty('--visual-height', `${Math.round(height)}px`)
  }

  onMounted(() => {
    apply()
    window.visualViewport?.addEventListener('resize', apply)
    window.visualViewport?.addEventListener('scroll', apply)
    window.addEventListener('resize', apply)
  })

  onBeforeUnmount(() => {
    window.visualViewport?.removeEventListener('resize', apply)
    window.visualViewport?.removeEventListener('scroll', apply)
    window.removeEventListener('resize', apply)
  })
}
