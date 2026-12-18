<script setup lang="ts">
import { reactive, ref } from 'vue'
import { Check, Coins, Gift, History, Plus, ShieldAlert, ShoppingBag, Sparkles, X } from '@lucide/vue'

import PageHeader from '@/quest/components/common/PageHeader.vue'
import PenaltyCenter from '@/quest/components/rewards/PenaltyCenter.vue'
import { useGameStore } from '@/quest/stores/game'

const game = useGameStore()
const activeTab = ref<'rewards' | 'penalties'>('rewards')
const modalOpen = ref(false)
const confirmRewardId = ref<string | null>(null)
const toast = ref('')
const form = reactive({ title: '', description: '', icon: '☕', cost: 30 })
const icons = ['☕', '🎬', '🎮', '📚', '🍰', '🌿', '🎁', '🛍️']

const notify = (message: string) => {
  toast.value = message
  window.setTimeout(() => (toast.value = ''), 2500)
}

const saveReward = () => {
  if (!form.title.trim() || form.cost < 1) return
  game.addReward({ title: form.title.trim(), description: form.description.trim() || '给努力过的自己一个奖励', icon: form.icon, cost: form.cost })
  Object.assign(form, { title: '', description: '', icon: '☕', cost: 30 })
  modalOpen.value = false
  notify('自定义奖励已放入商店')
}

const redeem = (id: string) => {
  const reward = game.activeRewards.find((item) => item.id === id)
  if (!reward) return
  if (game.redeemReward(id)) notify(`已兑换「${reward.title}」，去享受吧！`)
  confirmRewardId.value = null
}

const recentRedemptions = () => game.events.filter((event) => event.type === 'reward_redeemed').slice(0, 4)
</script>

<template>
  <div>
    <PageHeader eyebrow="REWARDS & PENALTIES" title="奖惩中心" description="让完成得到回应，也让未完成产生一项明确、可执行的后续挑战。">
      <button v-if="activeTab === 'rewards'" class="btn quest-primary" @click="modalOpen = true"><Plus :size="17" />自定义奖励</button>
    </PageHeader>

    <div class="reward-tabs" role="tablist">
      <button :class="{ active: activeTab === 'rewards' }" role="tab" @click="activeTab = 'rewards'"><Gift :size="17" />奖励商店</button>
      <button :class="{ active: activeTab === 'penalties' }" role="tab" @click="activeTab = 'penalties'"><ShieldAlert :size="17" />惩罚挑战<span v-if="game.pendingPenalties.length">{{ game.pendingPenalties.length }}</span></button>
    </div>

    <template v-if="activeTab === 'rewards'">
    <section class="wallet-banner">
      <div class="wallet-coin"><Coins :size="27" /></div>
      <div><p>你的冒险钱包</p><strong>{{ game.player.coins }}</strong><span>枚金币可以使用</span></div>
      <div class="wallet-copy"><Sparkles :size="18" /><p>奖励不是偷懒，而是对持续行动的认真回应。</p></div>
    </section>

    <div class="reward-layout">
      <section>
        <div class="section-title-row"><div><p class="eyebrow">AVAILABLE REWARDS</p><h2>可兑换奖励</h2></div><span class="soft-badge">{{ game.activeRewards.length }} 项</span></div>
        <div class="reward-grid">
          <article v-for="reward in game.activeRewards" :key="reward.id" class="reward-card">
            <div class="reward-top"><span class="reward-emoji">{{ reward.icon }}</span><span class="reward-price"><i></i>{{ reward.cost }}</span></div>
            <h3>{{ reward.title }}</h3><p>{{ reward.description }}</p>
            <div class="reward-afford" :class="{ enough: game.player.coins >= reward.cost }">
              <span v-if="game.player.coins >= reward.cost"><Check :size="13" />金币充足</span>
              <span v-else>还差 {{ reward.cost - game.player.coins }} 金币</span>
            </div>
            <button class="btn reward-button" :disabled="game.player.coins < reward.cost" @click="confirmRewardId = reward.id"><ShoppingBag :size="15" />兑换奖励</button>
          </article>
        </div>
      </section>

      <aside class="redemption-panel content-panel">
        <header><span><History :size="18" /></span><div><p class="eyebrow">RECENT</p><h2>最近兑换</h2></div></header>
        <div v-if="recentRedemptions().length" class="redemption-list">
          <article v-for="event in recentRedemptions()" :key="event.id"><span>🎁</span><div><strong>{{ event.title }}</strong><small>{{ new Date(event.occurredAt).toLocaleDateString('zh-CN') }}</small></div><b>{{ event.coinDelta }}</b></article>
        </div>
        <div v-else class="mini-empty"><Gift :size="25" /><p>还没有兑换记录</p></div>
      </aside>
    </div>
    </template>

    <PenaltyCenter v-else @notify="notify" />

    <div class="modal" :class="{ 'modal-open': modalOpen }">
      <div class="modal-box reward-modal-box">
        <header class="modal-heading"><div><p class="eyebrow">NEW REWARD</p><h2>添加自定义奖励</h2></div><button class="modal-close" @click="modalOpen = false"><X :size="20" /></button></header>
        <form @submit.prevent="saveReward">
          <label class="field-label">奖励名称</label><input v-model="form.title" class="input input-bordered field-control" placeholder="例如：看一集喜欢的剧" />
          <label class="field-label">奖励说明</label><textarea v-model="form.description" class="textarea textarea-bordered field-control" placeholder="提醒自己如何好好享受它"></textarea>
          <label class="field-label">选择图标</label><div class="icon-picker"><button v-for="icon in icons" :key="icon" type="button" :class="{ active: form.icon === icon }" @click="form.icon = icon">{{ icon }}</button></div>
          <label class="field-label">所需金币</label><input v-model.number="form.cost" type="number" min="1" max="99999" class="input input-bordered field-control" />
          <footer class="modal-actions"><button type="button" class="btn btn-ghost" @click="modalOpen = false">取消</button><button class="btn quest-primary"><Gift :size="16" />放入商店</button></footer>
        </form>
      </div><div class="modal-backdrop" @click="modalOpen = false"></div>
    </div>

    <div class="modal" :class="{ 'modal-open': Boolean(confirmRewardId) }">
      <div class="modal-box confirm-box">
        <span class="confirm-icon">🎁</span><h2>确认兑换这份奖励？</h2>
        <p>兑换后将扣除对应金币，记得真的去享受它。</p>
        <div class="modal-actions"><button class="btn btn-ghost" @click="confirmRewardId = null">再想想</button><button class="btn quest-primary" @click="confirmRewardId && redeem(confirmRewardId)">确认兑换</button></div>
      </div><div class="modal-backdrop" @click="confirmRewardId = null"></div>
    </div>
    <Transition name="toast"><div v-if="toast" class="toast-banner"><Gift :size="16" />{{ toast }}</div></Transition>
  </div>
</template>
