<script setup lang="ts">
import { onLaunch, onShow } from '@dcloudio/uni-app'
import { useAppStore } from '@/stores/app'
import { captureInvite } from '@/utils/invite'
import { chatSocket } from '@/utils/ws'

let badgeTimer: ReturnType<typeof setTimeout> | null = null

function scheduleBadge() {
  const store = useAppStore()
  if (!store.token) return
  if (badgeTimer) clearTimeout(badgeTimer)
  badgeTimer = setTimeout(() => {
    badgeTimer = null
    store.refreshBadges()
  }, 300)
}

onLaunch((options) => {
  captureInvite((options && options.query) || undefined)
  const store = useAppStore()
  store.bootstrap().then(() => {
    if (store.token) chatSocket.connect()
  })
  chatSocket.on('new_message', () => scheduleBadge())
  chatSocket.on('match_request', () => scheduleBadge())
  chatSocket.on('reconnected', () => scheduleBadge())
})

onShow(() => {
  captureInvite()
  const store = useAppStore()
  if (store.token) {
    chatSocket.connect()
    store.refreshBadges()
  }
})
</script>

<style>
@import './styles/common.css';
</style>
