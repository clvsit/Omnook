import { onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'

export function applyRouteQuery(targetRef, key = 'q') {
  const route = useRoute()
  const apply = () => {
    const value = route.query[key]
    if (typeof value === 'string' && value.trim()) targetRef.value = value
  }
  onMounted(apply)
  watch(() => route.query[key], apply)
  return route
}
