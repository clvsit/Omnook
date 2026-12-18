<template>
  <section class="sg-editor">
    <header class="sg-toolbar">
      <div>
        <div class="sg-title-row">
          <span class="sg-dag-badge">DAG</span>
          <h3>故事路线图</h3>
        </div>
        <p>{{ graphNodes.length }} 个 Prompt 节点 · {{ validEdges.length }} 条关系 · {{ rootCount }} 个起点</p>
      </div>
      <div class="sg-add-row">
        <select v-model="promptToAdd">
          <option value="">选择已有 Prompt…</option>
          <option v-for="prompt in availablePrompts" :key="prompt.id" :value="prompt.id">
            {{ prompt.title }} · {{ categoryLabel(prompt.categoryId) }}
          </option>
        </select>
        <button type="button" :disabled="!promptToAdd" @click="addNode">添加为节点</button>
      </div>
    </header>

    <div v-if="!graphNodes.length" class="sg-empty">
      <div class="sg-empty-icon">
        <span></span><span></span><span></span>
      </div>
      <h4>从已有 Prompt 开始编排故事</h4>
      <p>添加节点后，通过连接关系创建线性流程或多个剧情分支。</p>
    </div>

    <template v-else>
      <div class="sg-connect-bar">
        <span class="sg-connect-label">建立导向关系</span>
        <select v-model="connectSource">
          <option value="">起始 Prompt</option>
          <option v-for="node in graphNodes" :key="node.id" :value="node.id">{{ node.prompt?.title || '已失效节点' }}</option>
        </select>
        <span class="sg-arrow">→</span>
        <select v-model="connectTarget">
          <option value="">后续 Prompt</option>
          <option v-for="node in connectTargets" :key="node.id" :value="node.id">{{ node.prompt?.title || '已失效节点' }}</option>
        </select>
        <button type="button" :disabled="!connectSource || !connectTarget" @click="addEdge">连接</button>
        <span v-if="graphError" class="sg-error">{{ graphError }}</span>
      </div>

      <div class="sg-canvas-scroll">
        <div class="sg-canvas" :style="{ width: `${layout.width}px`, height: `${layout.height}px` }">
          <svg class="sg-edges" :width="layout.width" :height="layout.height" :viewBox="`0 0 ${layout.width} ${layout.height}`" aria-hidden="true">
            <defs>
              <marker id="sg-arrow-head" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto" markerUnits="strokeWidth">
                <path d="M0,0 L8,4 L0,8 Z" fill="#8aa37c" />
              </marker>
            </defs>
            <g v-for="edge in edgePaths" :key="edge.id">
              <path :d="edge.path" class="sg-edge-path" marker-end="url(#sg-arrow-head)" />
              <g v-if="edge.label" :transform="`translate(${edge.labelX}, ${edge.labelY})`">
                <rect :x="-Math.max(24, edge.label.length * 6) / 2" y="-10" :width="Math.max(24, edge.label.length * 6)" height="20" rx="10" class="sg-edge-label-bg" />
                <text text-anchor="middle" dominant-baseline="central" class="sg-edge-label">{{ edge.label }}</text>
              </g>
            </g>
          </svg>

          <article
            v-for="node in layout.nodes"
            :key="node.id"
            class="sg-node"
            :class="{ 'sg-node-missing': !node.prompt }"
            :style="{ transform: `translate(${node.x}px, ${node.y}px)` }"
            @click="node.prompt && $emit('open-prompt', node.prompt)"
          >
            <div class="sg-node-top">
              <span class="sg-node-index">{{ node.order }}</span>
              <span v-if="node.isRoot" class="sg-root-badge">起点</span>
              <span v-if="node.outDegree > 1" class="sg-branch-badge">{{ node.outDegree }} 个分支</span>
              <button type="button" title="从路线图移除" @click.stop="removeNode(node.id)">×</button>
            </div>
            <h4>{{ node.prompt?.title || 'Prompt 已不存在' }}</h4>
            <p>{{ node.prompt?.description || (node.prompt ? '点击打开完整 Prompt 与效果图库' : '请移除此节点') }}</p>
            <footer>
              <span>{{ node.prompt ? categoryLabel(node.prompt.categoryId) : '失效引用' }}</span>
              <strong>{{ node.prompt ? '打开 Prompt →' : '无法打开' }}</strong>
            </footer>
          </article>
        </div>
      </div>

      <div class="sg-relations">
        <div class="sg-relations-head">
          <h4>路线关系</h4>
          <span>同一节点可连接多个后续 Prompt，从而形成分支</span>
        </div>
        <div v-if="!validEdges.length" class="sg-no-relations">尚未建立关系，所有节点当前都是独立起点。</div>
        <div v-else class="sg-relation-list">
          <div v-for="edge in relationEdges" :key="edge.id" class="sg-relation-item">
            <span class="sg-relation-node">{{ edge.sourceTitle }}</span>
            <span class="sg-relation-arrow">→</span>
            <span class="sg-relation-node">{{ edge.targetTitle }}</span>
            <input :value="edge.label" placeholder="分支条件（可选）" @input="updateEdgeLabel(edge.id, $event.target.value)" />
            <button type="button" title="删除关系" @click="removeEdge(edge.id)">删除</button>
          </div>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    default: () => ({ nodes: [], edges: [] })
  },
  prompts: {
    type: Array,
    default: () => []
  },
  categories: {
    type: Array,
    default: () => []
  },
  currentPromptId: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:modelValue', 'change', 'open-prompt'])
const promptToAdd = ref('')
const connectSource = ref('')
const connectTarget = ref('')
const graphError = ref('')

const makeId = (prefix) => {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID()
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

const graph = computed(() => ({
  nodes: Array.isArray(props.modelValue?.nodes) ? props.modelValue.nodes : [],
  edges: Array.isArray(props.modelValue?.edges) ? props.modelValue.edges : []
}))

const promptMap = computed(() => new Map(props.prompts.map(prompt => [prompt.id, prompt])))
const categoryMap = computed(() => new Map(props.categories.map(category => [category.id, category.name])))
const categoryLabel = (categoryId) => categoryMap.value.get(categoryId) || '未分类'

const graphNodes = computed(() => graph.value.nodes.map(node => ({
  ...node,
  prompt: promptMap.value.get(node.promptId) || null
})))

const nodeIds = computed(() => new Set(graph.value.nodes.map(node => node.id)))
const validEdges = computed(() => graph.value.edges.filter(edge =>
  nodeIds.value.has(edge.source) && nodeIds.value.has(edge.target) && edge.source !== edge.target
))

const availablePrompts = computed(() => {
  const used = new Set(graph.value.nodes.map(node => node.promptId))
  return props.prompts
    .filter(prompt => prompt.id !== props.currentPromptId && prompt.type !== 'storyline' && !used.has(prompt.id))
    .sort((a, b) => (a.title || '').localeCompare(b.title || '', 'zh-CN'))
})

const rootCount = computed(() => {
  const targets = new Set(validEdges.value.map(edge => edge.target))
  return graph.value.nodes.filter(node => !targets.has(node.id)).length
})

const connectTargets = computed(() => graphNodes.value.filter(node => node.id !== connectSource.value))

const layout = computed(() => {
  const nodes = graphNodes.value
  if (!nodes.length) return { nodes: [], positions: new Map(), width: 760, height: 360 }

  const ids = new Set(nodes.map(node => node.id))
  const indegree = new Map(nodes.map(node => [node.id, 0]))
  const outgoing = new Map(nodes.map(node => [node.id, []]))
  validEdges.value.forEach(edge => {
    if (!ids.has(edge.source) || !ids.has(edge.target)) return
    indegree.set(edge.target, (indegree.get(edge.target) || 0) + 1)
    outgoing.get(edge.source).push(edge.target)
  })

  const level = new Map(nodes.map(node => [node.id, 0]))
  const queue = nodes.filter(node => indegree.get(node.id) === 0).map(node => node.id)
  const visited = new Set()
  while (queue.length) {
    const current = queue.shift()
    if (visited.has(current)) continue
    visited.add(current)
    for (const target of outgoing.get(current) || []) {
      level.set(target, Math.max(level.get(target) || 0, (level.get(current) || 0) + 1))
      indegree.set(target, indegree.get(target) - 1)
      if (indegree.get(target) === 0) queue.push(target)
    }
  }

  let fallbackLevel = Math.max(0, ...level.values()) + 1
  nodes.forEach(node => {
    if (!visited.has(node.id)) level.set(node.id, fallbackLevel++)
  })

  const groups = new Map()
  nodes.forEach(node => {
    const nodeLevel = level.get(node.id) || 0
    if (!groups.has(nodeLevel)) groups.set(nodeLevel, [])
    groups.get(nodeLevel).push(node)
  })

  const positions = new Map()
  const arranged = []
  let order = 1
  const targets = new Set(validEdges.value.map(edge => edge.target))
  const outDegrees = new Map()
  validEdges.value.forEach(edge => outDegrees.set(edge.source, (outDegrees.get(edge.source) || 0) + 1))
  for (const [nodeLevel, group] of [...groups.entries()].sort((a, b) => a[0] - b[0])) {
    group.forEach((node, row) => {
      const positioned = {
        ...node,
        x: 38 + nodeLevel * 300,
        y: 36 + row * 168,
        order: order++,
        isRoot: !targets.has(node.id),
        outDegree: outDegrees.get(node.id) || 0
      }
      arranged.push(positioned)
      positions.set(node.id, positioned)
    })
  }

  const maxLevel = Math.max(0, ...level.values())
  const maxRows = Math.max(1, ...[...groups.values()].map(group => group.length))
  return {
    nodes: arranged,
    positions,
    width: Math.max(760, 38 + (maxLevel + 1) * 300),
    height: Math.max(360, 58 + maxRows * 168)
  }
})

const edgePaths = computed(() => validEdges.value.map(edge => {
  const source = layout.value.positions.get(edge.source)
  const target = layout.value.positions.get(edge.target)
  if (!source || !target) return null
  const startX = source.x + 232
  const startY = source.y + 68
  const endX = target.x - 8
  const endY = target.y + 68
  const curve = Math.max(60, (endX - startX) * 0.45)
  return {
    ...edge,
    path: `M ${startX} ${startY} C ${startX + curve} ${startY}, ${endX - curve} ${endY}, ${endX} ${endY}`,
    labelX: (startX + endX) / 2,
    labelY: (startY + endY) / 2 - 10
  }
}).filter(Boolean))

const relationEdges = computed(() => validEdges.value.map(edge => ({
  ...edge,
  sourceTitle: promptMap.value.get(graph.value.nodes.find(node => node.id === edge.source)?.promptId)?.title || '失效节点',
  targetTitle: promptMap.value.get(graph.value.nodes.find(node => node.id === edge.target)?.promptId)?.title || '失效节点'
})))

const updateGraph = (nextGraph) => {
  emit('update:modelValue', nextGraph)
  emit('change')
}

const addNode = () => {
  if (!promptToAdd.value) return
  const node = { id: makeId('node'), promptId: promptToAdd.value }
  updateGraph({ nodes: [...graph.value.nodes, node], edges: [...graph.value.edges] })
  connectSource.value = connectSource.value || node.id
  promptToAdd.value = ''
  graphError.value = ''
}

const removeNode = (nodeId) => {
  updateGraph({
    nodes: graph.value.nodes.filter(node => node.id !== nodeId),
    edges: graph.value.edges.filter(edge => edge.source !== nodeId && edge.target !== nodeId)
  })
  if (connectSource.value === nodeId) connectSource.value = ''
  if (connectTarget.value === nodeId) connectTarget.value = ''
}

const hasPath = (start, goal, edges) => {
  const outgoing = new Map()
  edges.forEach(edge => {
    if (!outgoing.has(edge.source)) outgoing.set(edge.source, [])
    outgoing.get(edge.source).push(edge.target)
  })
  const stack = [start]
  const seen = new Set()
  while (stack.length) {
    const current = stack.pop()
    if (current === goal) return true
    if (seen.has(current)) continue
    seen.add(current)
    stack.push(...(outgoing.get(current) || []))
  }
  return false
}

const addEdge = () => {
  const source = connectSource.value
  const target = connectTarget.value
  if (!source || !target) return
  if (validEdges.value.some(edge => edge.source === source && edge.target === target)) {
    graphError.value = '这条关系已经存在。'
    return
  }
  if (hasPath(target, source, validEdges.value)) {
    graphError.value = '该连接会形成循环；故事路线图需要保持为 DAG。'
    return
  }
  updateGraph({
    nodes: [...graph.value.nodes],
    edges: [...graph.value.edges, { id: makeId('edge'), source, target, label: '' }]
  })
  connectSource.value = target
  connectTarget.value = ''
  graphError.value = ''
}

const removeEdge = (edgeId) => {
  updateGraph({ nodes: [...graph.value.nodes], edges: graph.value.edges.filter(edge => edge.id !== edgeId) })
}

const updateEdgeLabel = (edgeId, label) => {
  updateGraph({
    nodes: [...graph.value.nodes],
    edges: graph.value.edges.map(edge => edge.id === edgeId ? { ...edge, label } : edge)
  })
}

watch(connectSource, () => {
  if (connectTarget.value === connectSource.value) connectTarget.value = ''
  graphError.value = ''
})
</script>

<style scoped>
.sg-editor { overflow: hidden; border: 1px solid #dedfd5; border-radius: 12px; background: #fffefa; }
.sg-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 16px; border-bottom: 1px solid #e1e4d9; background: #f4f7f0; }
.sg-title-row { display: flex; align-items: center; gap: 8px; }
.sg-title-row h3 { color: #293c31; font-size: 15px; font-weight: 800; }
.sg-toolbar p { margin-top: 3px; color: #7b8275; font-size: 11px; }
.sg-dag-badge { padding: 3px 7px; border-radius: 6px; color: #fff; background: #35674e; font-size: 9px; font-weight: 900; letter-spacing: .08em; }
.sg-add-row { display: flex; gap: 7px; min-width: 360px; }
.sg-add-row select, .sg-connect-bar select { min-width: 0; height: 36px; border: 1px solid #d5dfcc; border-radius: 9px; color: #293c31; background: #fffefa; padding: 0 10px; font-size: 12px; outline: none; }
.sg-add-row select { flex: 1; }
.sg-add-row button, .sg-connect-bar button { flex: 0 0 auto; padding: 0 12px; border-radius: 9px; color: #fff; background: #35674e; font-size: 11px; font-weight: 750; }
.sg-add-row button:disabled, .sg-connect-bar button:disabled { cursor: not-allowed; opacity: .4; }
.sg-empty { display: flex; min-height: 310px; flex-direction: column; align-items: center; justify-content: center; padding: 28px; text-align: center; }
.sg-empty-icon { position: relative; width: 90px; height: 48px; }
.sg-empty-icon::before, .sg-empty-icon::after { position: absolute; top: 23px; height: 2px; content: ''; background: #c5d4bc; }
.sg-empty-icon::before { left: 20px; width: 50px; }
.sg-empty-icon::after { left: 45px; width: 30px; transform: rotate(-28deg); transform-origin: left; }
.sg-empty-icon span { position: absolute; z-index: 1; top: 16px; width: 16px; height: 16px; border: 4px solid #e5ecdf; border-radius: 50%; background: #35674e; }
.sg-empty-icon span:nth-child(1) { left: 8px; }.sg-empty-icon span:nth-child(2) { left: 38px; }.sg-empty-icon span:nth-child(3) { right: 4px; top: 0; }
.sg-empty h4 { color: #293c31; font-size: 14px; font-weight: 750; }.sg-empty p { margin-top: 5px; color: #7b8275; font-size: 12px; }
.sg-connect-bar { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-bottom: 1px solid #e1e4d9; background: #fffefa; }
.sg-connect-label { color: #35674e; font-size: 11px; font-weight: 750; }.sg-connect-bar select { width: 190px; }.sg-arrow { color: #6d8a62; font-weight: 900; }.sg-error { color: #e11d48; font-size: 10px; font-weight: 650; }
.sg-canvas-scroll { overflow: auto; border-bottom: 1px solid #e1e4d9; background-color: #f7f8f2; background-image: radial-gradient(#d5dfcc 1px, transparent 1px); background-size: 18px 18px; }
.sg-canvas { position: relative; min-width: 100%; }
.sg-edges { position: absolute; inset: 0; overflow: visible; pointer-events: none; }
.sg-edge-path { fill: none; stroke: #8aa37c; stroke-width: 2; opacity: .8; }.sg-edge-label-bg { fill: #fffefa; stroke: #d5dfcc; }.sg-edge-label { fill: #35674e; font-size: 9px; font-weight: 700; }
.sg-node { position: absolute; width: 232px; height: 136px; padding: 12px; border: 1px solid #d5dfcc; border-radius: 12px; background: #fffefa; box-shadow: none; cursor: pointer; transition: border-color .16s, box-shadow .16s, transform .16s; }
.sg-node:hover { border-color: #7a9b69; box-shadow: 0 8px 18px -14px rgba(47, 73, 48, .45); }
.sg-node-top { display: flex; align-items: center; gap: 5px; height: 22px; }
.sg-node-index { display: flex; width: 22px; height: 22px; align-items: center; justify-content: center; border-radius: 7px; color: #fff; background: #35674e; font-size: 9px; font-weight: 800; }
.sg-root-badge, .sg-branch-badge { padding: 2px 6px; border-radius: 999px; font-size: 9px; font-weight: 750; }.sg-root-badge { color: #345d40; background: #e4ebdc; }.sg-branch-badge { color: #8a6230; background: #f6edd8; }
.sg-node-top button { margin-left: auto; width: 22px; height: 22px; border-radius: 7px; color: #7b8275; background: #eef1e6; font-size: 15px; line-height: 1; }.sg-node-top button:hover { color: #e11d48; background: #fff1f2; }
.sg-node h4 { overflow: hidden; margin-top: 8px; color: #293c31; font-size: 13px; font-weight: 800; text-overflow: ellipsis; white-space: nowrap; }
.sg-node > p { display: -webkit-box; overflow: hidden; min-height: 32px; margin-top: 4px; color: #7b8275; font-size: 10px; line-height: 1.55; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
.sg-node footer { display: flex; align-items: center; justify-content: space-between; margin-top: 8px; color: #8b9484; font-size: 9px; }.sg-node footer strong { color: #35674e; font-size: 9px; }.sg-node-missing { border-color: #fecdd3; background: #fff1f2; }
.sg-relations { padding: 14px 16px 16px; background: #fffefa; }.sg-relations-head { display: flex; align-items: baseline; gap: 9px; }.sg-relations-head h4 { color: #293c31; font-size: 12px; font-weight: 800; }.sg-relations-head span { color: #7b8275; font-size: 10px; }
.sg-no-relations { margin-top: 9px; padding: 10px; border-radius: 9px; color: #7b8275; background: #f4f6ef; font-size: 10px; }
.sg-relation-list { display: flex; flex-direction: column; gap: 6px; margin-top: 9px; }.sg-relation-item { display: grid; grid-template-columns: minmax(80px,1fr) auto minmax(80px,1fr) 160px auto; align-items: center; gap: 7px; padding: 7px 9px; border-radius: 10px; background: #f4f6ef; }
.sg-relation-node { overflow: hidden; color: #3d4f40; font-size: 10px; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }.sg-relation-arrow { color: #6d8a62; }.sg-relation-item input { min-width: 0; height: 28px; border: 1px solid #dce1d3; border-radius: 7px; padding: 0 8px; color: #293c31; background: #fffefa; font-size: 10px; outline: none; }.sg-relation-item input:focus { border-color: #7a9b69; }.sg-relation-item button { color: #e11d48; font-size: 10px; font-weight: 700; }
@media (max-width: 900px) { .sg-toolbar { align-items: stretch; flex-direction: column; }.sg-add-row { min-width: 0; }.sg-connect-bar { align-items: stretch; flex-wrap: wrap; }.sg-connect-bar select { flex: 1; width: auto; min-width: 150px; }.sg-relation-item { grid-template-columns: 1fr auto 1fr; }.sg-relation-item input { grid-column: 1 / 3; }.sg-relation-item button { grid-column: 3; grid-row: 2; } }
</style>
