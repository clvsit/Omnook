<template>
  <section ref="workspaceEl" class="pm-workspace">
    <header class="pm-library-header" :inert="batchMove.busy">
      <div class="pm-library-heading"><h1>Prompt 管理</h1><span>{{ categories.length }} 个类目 · {{ prompts.length }} 项内容</span></div>
      <div class="pm-library-actions">
        <button type="button" class="pm-library-create" @click="openCategoryDialog(null)"><span aria-hidden="true">＋</span> 新建类目</button>
        <button ref="cleanupButton" type="button" class="pm-cleanup-trigger" @click="openCleanup">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5m4-5v5" stroke-linecap="round" stroke-linejoin="round" /></svg>
          清理孤立文件
        </button>
      </div>
    </header>

    <div v-if="activityError" class="pm-sync-error" role="alert">{{ activityError }} <button @click="syncActivity">重试</button></div>
  <div class="pm-root" :class="selectedCategoryId ? 'pm-root-editor' : 'pm-root-categories'">
    <!-- 外层：先选择类目 -->
    <section v-if="!selectedCategoryId" class="pm-panel pm-category-panel flex flex-col">
      <div class="pm-category-toolbar">
        <div class="pm-search">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <input v-model="categoryQuery" type="search" placeholder="搜索类目" aria-label="搜索类目">
        </div>
        <select v-model="categorySort" class="pm-category-sort" aria-label="类目排序">
          <option value="default">默认顺序</option>
          <option value="name">按名称</option>
          <option value="count">按数量</option>
        </select>
      </div>

      <div class="pm-shortcuts">
      <button type="button" class="pm-cat-banner" @click="selectCategory(ALL_CATEGORY_ID)">
        <span class="pm-cat-all-icon" aria-hidden="true">✦</span>
        <span class="pm-cat-banner-copy">
          <strong>全部 Prompt</strong>
          <small>跨分类浏览与搜索</small>
        </span>
        <span class="pm-count-pill">{{ prompts.length }}</span>
      </button>
      <button type="button" class="pm-cat-banner" @click="selectCategory(ALL_CATEGORY_ID, 'favorite')">
        <span class="pm-cat-all-icon" aria-hidden="true">★</span>
        <span class="pm-cat-banner-copy"><strong>我的收藏</strong><small>已加星的内容</small></span>
        <span class="pm-count-pill">{{ favoriteCount }}</span>
      </button>
      <button type="button" class="pm-cat-banner" @click="selectCategory(ALL_CATEGORY_ID, 'history')">
        <span class="pm-cat-all-icon" aria-hidden="true">◷</span>
        <span class="pm-cat-banner-copy"><strong>使用记录</strong><small>按最近复制时间排列</small></span>
        <span class="pm-count-pill">{{ usageCount }}</span>
      </button>
      </div>

      <div class="pm-category-grid pm-scroll">
        <div v-if="categories.length && categoryCards.length === 0" class="pm-empty pm-empty-compact">
          <p>没有匹配的类目</p>
        </div>

        <div v-for="card in categoryCards" :key="card.category.id" role="button" tabindex="0"
          class="pm-cat-item"
          :style="{ '--pm-cat-color': categoryColor(card.category.id) }"
          @click="selectCategory(card.category.id)" @keydown.enter.self="selectCategory(card.category.id)" @keydown.space.self.prevent="selectCategory(card.category.id)">
          <span class="pm-cat-band" aria-hidden="true"></span>
          <div class="pm-cat-card-top">
            <span class="pm-cat-mark" aria-hidden="true">{{ categoryInitial(card.category.name) }}</span>
            <div class="pm-cat-actions">
              <button @click.stop="openCategoryDialog(card.category)" class="pm-icon-btn" title="重命名">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                </svg>
              </button>
              <button @click.stop="confirmDeleteCategory(card.category)" class="pm-icon-btn pm-danger" title="删除">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            </div>
          </div>
          <h3 class="pm-cat-name">{{ card.category.name }}</h3>
          <p class="pm-cat-count">故事线 {{ card.storylines }} · Prompt {{ card.prompts }}</p>
          <ul v-if="card.previews.length" class="pm-cat-preview">
            <li v-for="(title, index) in card.previews" :key="`${card.category.id}-${index}`">{{ title }}</li>
          </ul>
          <p v-else class="pm-cat-empty-note">还没有内容</p>
        </div>

        <button type="button" class="pm-cat-create" @click="openCategoryDialog(null)">
          <span aria-hidden="true">＋</span>
          <strong>新建类目</strong>
          <small v-if="categories.length === 0">从这里开始整理故事线和 Prompt</small>
        </button>
      </div>
    </section>

    <template v-if="selectedCategoryId">
      <div class="pm-category-bar" :inert="batchMove.busy">
        <button type="button" class="pm-category-back" @click="selectCategory(null)" title="返回类目列表">
          <span aria-hidden="true">←</span> 全部类目
        </button>
        <span class="pm-category-divider" aria-hidden="true">/</span>
        <span class="pm-category-current">{{ selectedCategoryLabel }}</span>
        <div v-if="selectedCategory" class="pm-category-bar-actions">
          <button type="button" @click="openCategoryDialog(selectedCategory)">编辑类目</button>
          <button type="button" class="is-danger" @click="confirmDeleteCategory(selectedCategory)">删除类目</button>
        </div>
      </div>
      <div class="pm-inner-panels" :class="{ 'pm-inner-panels-browse': !selectedPrompt }">

    <!-- 内层左侧：故事线与 Prompt 列表 -->
    <section class="pm-panel pm-list-panel flex-shrink-0 flex flex-col">
      <div class="pm-panel-head pm-grad-violet">
        <div class="flex items-center gap-2">
          <div class="pm-icon-chip">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z" />
            </svg>
          </div>
          <div>
            <h2 class="pm-panel-title">故事线 / Prompt</h2>
            <p class="pm-panel-sub">
              {{ selectedCategoryId ? `${currentPrompts.length} 个 · ${selectedCategoryLabel}` : '请选择类目' }}
            </p>
          </div>
        </div>
        <div class="pm-head-tools">
          <button v-if="activityFilter === 'all'" type="button" class="pm-batch-toggle" :aria-pressed="batchSelecting" :disabled="batchMove.busy || dragState.saving || saving" @click="toggleBatchSelection">
            {{ batchSelecting ? '完成' : '批量迁移' }}
          </button>
          <button v-if="canReorderPrompts" type="button" class="pm-help" data-help="拖动卡片左侧手柄调整顺序，也可将 Prompt 拖到其他故事线" aria-label="查看排序说明" @mouseenter="openHelp" @mouseleave="scheduleHideHelp" @focus="openHelp" @blur="scheduleHideHelp">i</button>
          <button v-if="!batchSelecting" @click="openPromptDialog(null)" :disabled="!canCreatePrompt" class="pm-add-btn pm-add-violet" :title="canCreatePrompt ? '添加故事线或 Prompt' : '请先选择具体分类'">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 4v16m8-8H4" />
            </svg>
          </button>
        </div>
      </div>

      <div class="pm-list-controls">
        <div class="pm-search">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <input ref="promptSearchInput" v-model="searchQuery" type="text" placeholder="搜索标题、描述或内容..." :disabled="batchMove.busy" />
        </div>
        <select v-model="activityFilter" class="pm-prompt-sort" aria-label="收藏与使用记录" :disabled="batchSelecting || dragState.saving || Boolean(dragState.draggingId)">
          <option value="all">全部内容</option>
          <option value="favorite">我的收藏</option>
          <option value="history">使用记录</option>
        </select>
        <button v-if="activityFilter === 'history' && selectedCategoryId === ALL_CATEGORY_ID && usageCount" type="button" class="pm-tool-btn" @click="confirmClearUsage">清空记录</button>
        <select v-if="activityFilter !== 'history'" v-model="promptSort" class="pm-prompt-sort" aria-label="Prompt 排序" :disabled="batchMove.busy || dragState.saving || Boolean(dragState.draggingId)">
          <option value="default">默认顺序</option>
          <option value="createdAt-desc">创建时间：最新在前</option>
          <option value="createdAt-asc">创建时间：最早在前</option>
          <option value="updatedAt-desc">修改时间：最新在前</option>
          <option value="updatedAt-asc">修改时间：最早在前</option>
        </select>
      </div>

      <div v-if="batchSelecting" class="pm-batch-toolbar" :aria-busy="batchMove.busy">
        <div class="pm-batch-summary">
          <label><input type="checkbox" :checked="allBatchVisibleSelected" :indeterminate="someBatchVisibleSelected && !allBatchVisibleSelected" :disabled="batchMove.busy || !batchVisibleRoots.length" @change="toggleBatchVisible($event.target.checked)" /> 全选当前结果</label>
          <span aria-live="polite">已选 {{ batchSelectedItems.length }} 项<span v-if="batchIncludedCount">（含下属共 {{ batchIncludedCount }} 项）</span></span>
          <button type="button" :disabled="batchMove.busy || !batchSelectedItems.length" @click="batchSelection = new Set()">清空</button>
        </div>
        <p class="pm-batch-hint">故事线将连同全部下属 Prompt 迁移；单独迁移子项需先移出故事线。</p>
        <div class="pm-batch-destination">
          <label for="pm-batch-category">迁移至</label>
          <select id="pm-batch-category" v-model="batchMove.categoryId" class="pm-input" :disabled="batchMove.busy" @change="batchMove.error = ''">
            <option value="" disabled>选择目标类目</option>
            <option v-for="cat in batchTargetCategories" :key="cat.id" :value="cat.id">{{ cat.name }}</option>
          </select>
          <button type="button" class="pm-batch-submit" :disabled="batchMove.busy || !batchMovingCount" @click="moveSelectedPrompts">{{ batchMove.busy ? '迁移中…' : `迁移${batchMovingCount ? ` ${batchMovingCount} 项` : ''}` }}</button>
        </div>
        <p v-if="batchMove.error" class="pm-batch-error" role="alert">{{ batchMove.error }}</p>
      </div>

      <div class="flex-1 overflow-y-auto pm-scroll px-2.5 pb-3">
        <div v-if="!selectedCategoryId" class="pm-empty">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z" />
          </svg>
          <p>请先选择类目</p>
        </div>
        <div v-else-if="filteredPrompts.length === 0" class="pm-empty">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          <p>{{ searchQuery ? '无匹配结果' : activityFilter === 'history' ? '暂无使用记录' : activityFilter === 'favorite' ? '暂无收藏' : '暂无 Prompt' }}</p>
          <span>{{ searchQuery ? '尝试其他关键词' : activityFilter === 'history' ? '成功复制后，记录会出现在这里。' : activityFilter === 'favorite' ? '点击星标即可收藏。' : '点击右上角添加' }}</span>
        </div>

        <div v-for="group in promptGroups" :key="group.id" class="pm-story-group">
          <div v-if="group.storyline" class="pm-card pm-storyline-card"
            :class="{ 'pm-card-batch-selected': batchSelecting && batchSelection.has(group.storyline.id), 'pm-card-active': selectedPromptId === group.storyline.id, 'pm-card-dragging': dragState.draggingId === group.storyline.id, 'pm-card-drop-before': dragState.dropTargetId === group.storyline.id && dragState.dropPosition === 'before', 'pm-card-drop-after': dragState.dropTargetId === group.storyline.id && dragState.dropPosition === 'after', 'pm-card-drop-inside': dragState.dropTargetId === group.storyline.id && dragState.dropPosition === 'inside' }"
            @dragover="onDragOverCard($event, group.storyline)"
            @dragleave="onDragLeaveCard($event)"
            @drop="onDropCard($event, group.storyline)"
            @click="batchSelecting ? toggleBatchPrompt(group.storyline) : selectPrompt(group.storyline)">
            <input v-if="batchSelecting" type="checkbox" class="pm-batch-checkbox" :checked="batchSelection.has(group.storyline.id)" :disabled="batchMove.busy" :aria-label="`选择故事线 ${group.storyline.title} 及其全部 Prompt`" @click.stop @change="toggleBatchPrompt(group.storyline)" />
            <span v-if="canReorderPrompts" class="pm-drag-handle" draggable="true" title="拖动故事线调整顺序"
              @click.stop @dragstart.stop="onDragStart($event, group.storyline)" @dragend.stop="onDragEnd">
              <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><circle cx="6" cy="5" r="1.4"/><circle cx="14" cy="5" r="1.4"/><circle cx="6" cy="10" r="1.4"/><circle cx="14" cy="10" r="1.4"/><circle cx="6" cy="15" r="1.4"/><circle cx="14" cy="15" r="1.4"/></svg>
            </span>
            <button
              type="button"
              class="pm-story-toggle"
              :class="{ 'is-collapsed': isStoryCollapsed(group.storyline.id) }"
              :disabled="Boolean(searchQuery) || batchMove.busy"
              :aria-expanded="!isStoryCollapsed(group.storyline.id)"
              :title="searchQuery ? '搜索时自动展开' : (isStoryCollapsed(group.storyline.id) ? '展开故事线' : '折叠故事线')"
              @click.stop="toggleStoryline(group.storyline.id)"
            >
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
                <path d="m6 8 4 4 4-4" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>
            <div class="pm-storyline-mark">◷</div>
            <div class="pm-card-body">
              <h3 class="pm-card-title">{{ group.storyline.title }}</h3>
              <div class="pm-card-meta">
                <span>{{ group.children.length }} 个 Prompt</span>
                <span v-if="selectedCategoryId === ALL_CATEGORY_ID" class="pm-card-category">{{ categoryName(group.storyline.categoryId) }}</span>
              </div>
            </div>
            <button v-if="!batchSelecting" class="pm-star" :disabled="pendingFavorites.has(group.id)" :aria-pressed="!!activities[group.id]?.favorite" :aria-label="'收藏故事线 ' + group.storyline.title" @click.stop="toggleFavorite(group.id)">★</button>
            <button v-if="!batchSelecting && selectedCategoryId !== ALL_CATEGORY_ID" @click.stop="openPromptDialog(null, group.storyline.id)" class="pm-story-add" title="在该故事线中添加 Prompt">+</button>
            <div v-if="!batchSelecting" class="pm-card-actions">
              <button @click.stop="openPromptDialog(group.storyline)" class="pm-icon-btn" title="编辑">✎</button>
              <button @click.stop="confirmDeletePrompt(group.storyline)" class="pm-icon-btn pm-danger" title="删除">×</button>
            </div>
          </div>
          <div v-else class="pm-orphan-label">{{ activityFilter === 'history' ? '最近使用' : activityFilter === 'favorite' ? '我的收藏' : '无故事线 Prompt' }} <span>{{ group.children.length }}</span></div>

          <template v-if="!group.storyline || !isStoryCollapsed(group.storyline.id)">
            <div v-for="prompt in group.children" :key="prompt.id" class="pm-card pm-child-card"
              :class="{ 'pm-card-batch-selected': batchSelecting && batchSelection.has(prompt.storylineId || prompt.id), 'pm-card-active': selectedPromptId === prompt.id, 'pm-card-dragging': dragState.draggingId === prompt.id, 'pm-card-drop-before': dragState.dropTargetId === prompt.id && dragState.dropPosition === 'before', 'pm-card-drop-after': dragState.dropTargetId === prompt.id && dragState.dropPosition === 'after' }"
              @dragover="onDragOverCard($event, prompt)"
              @dragleave="onDragLeaveCard($event)"
              @drop="onDropCard($event, prompt)"
              @click="batchSelecting ? toggleBatchPrompt(prompt) : selectPrompt(prompt)">
              <div class="pm-tree-rail"></div>
              <input v-if="batchSelecting" type="checkbox" class="pm-batch-checkbox" :checked="batchSelection.has(prompt.storylineId || prompt.id)" :disabled="batchMove.busy || Boolean(prompt.storylineId)" :aria-label="`选择 ${prompt.title}`" :title="prompt.storylineId ? '请勾选所属故事线整体迁移；单独迁移需先移出故事线' : `选择 ${prompt.title}`" @click.stop @change="toggleBatchPrompt(prompt)" />
              <span v-if="canReorderPrompts" class="pm-drag-handle" draggable="true" title="拖动调整顺序或移动到其他故事线"
                @click.stop @dragstart.stop="onDragStart($event, prompt)" @dragend.stop="onDragEnd">
                <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><circle cx="6" cy="5" r="1.4"/><circle cx="14" cy="5" r="1.4"/><circle cx="6" cy="10" r="1.4"/><circle cx="14" cy="10" r="1.4"/><circle cx="6" cy="15" r="1.4"/><circle cx="14" cy="15" r="1.4"/></svg>
              </span>
              <div class="pm-card-thumb">
              <img v-if="prompt.hasImage" :src="thumbnailImageUrl(prompt)" alt="" loading="lazy" decoding="async" @error="onImgError(prompt, $event)" />
                <div v-else class="pm-card-thumb-ph">✦</div>
              </div>
              <div class="pm-card-body">
                <h3 class="pm-card-title">{{ prompt.title }}</h3>
                <p v-if="prompt.description" class="pm-card-desc">{{ prompt.description }}</p>
                <div class="pm-card-meta">
                  <span v-if="(prompt.variants?.length || 0) > 1">{{ prompt.variants.length }} 个变体</span>
                  <span v-if="prompt.type === 'storyline'">故事线</span>
                  <span v-if="activities[prompt.id]?.count">复制 {{ activities[prompt.id].count }} 次 · {{ formatDate(activities[prompt.id].lastUsedAt) }}</span>
                  <span v-else>{{ formatDate(prompt.updatedAt) }}</span>
                </div>
              </div>
              <button v-if="!batchSelecting" class="pm-star" :disabled="pendingFavorites.has(prompt.id)" :aria-pressed="!!activities[prompt.id]?.favorite" :aria-label="'收藏 ' + prompt.title" @click.stop="toggleFavorite(prompt.id)">★</button>
              <div v-if="!batchSelecting" class="pm-card-actions">
                <button @click.stop="openPromptDialog(prompt)" class="pm-icon-btn" title="编辑">✎</button>
                <button @click.stop="confirmDeletePrompt(prompt)" class="pm-icon-btn pm-danger" title="删除">×</button>
              </div>
            </div>
          </template>
        </div>
      </div>
    </section>

    <!-- 右侧：详情编辑 -->
    <section v-if="selectedPrompt" class="pm-panel pm-detail-panel flex-1 min-w-0 flex flex-col">
        <!-- 顶部工具栏 -->
        <div class="pm-detail-head pm-grad-rose">
          <div class="pm-detail-identity">
            <div class="pm-icon-chip">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
              </svg>
            </div>
            <div class="min-w-0">
              <h2 class="pm-panel-title truncate">编辑 Prompt</h2>
              <p class="pm-panel-sub truncate">{{ selectedPrompt.title }}</p>
            </div>
          </div>
          <div class="pm-detail-actions">
            <button class="pm-tool-btn" :disabled="pendingFavorites.has(selectedPrompt.id)" :aria-pressed="!!activities[selectedPrompt.id]?.favorite" @click="toggleFavorite(selectedPrompt.id)">{{ activities[selectedPrompt.id]?.favorite ? '★ 已收藏' : '☆ 收藏' }}</button>
            <button @click="copyContent" class="pm-tool-btn" title="复制内容" :disabled="selectedPrompt.type === 'standard' && !selectedVariantId">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
              </svg>
              <span>复制</span>
            </button>
            <button @click="savePrompt" :disabled="saving" class="pm-save-btn">
              <svg v-if="saving" class="animate-spin h-4 w-4" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
              </svg>
              <svg v-else xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
              <span>保存</span>
            </button>
            <button type="button" class="pm-tool-btn pm-detail-close" title="关闭编辑" aria-label="关闭 Prompt 编辑面板" :disabled="detailBusy" @click="closePromptDetail">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" stroke-linecap="round" /></svg>
              <span>关闭</span>
            </button>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto pm-scroll">
          <div class="grid grid-cols-1 lg:grid-cols-[260px_1fr] gap-5 p-5">
            <!-- 左：效果图片 + 元信息 -->
            <div class="space-y-4">
              <div>
                <label class="pm-field-label">效果图片</label>
                <div class="pm-image-area" @click="triggerImageUpload" @dragover.prevent="onDragOver" @dragleave.prevent="isDragOver = false" @drop.prevent="onImageDrop"
                  :class="{ 'pm-drag-over': isDragOver }">
                  <img v-if="selectedPrompt.hasImage && !imageError" :src="thumbnailImageUrl(selectedPrompt)" alt="效果" decoding="async" @error="onImgError(selectedPrompt, $event)" />
                  <div v-else class="pm-image-ph">
                    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                    </svg>
                    <p>点击或拖拽上传</p>
                    <span>展示生成效果</span>
                  </div>
                  <button v-if="selectedPrompt.hasImage && !imageError" @click.stop="openPreview" class="pm-expand-btn" title="查看大图">
                    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                    </svg>
                  </button>
                  <input ref="imageInput" type="file" accept="image/*" class="hidden" @change="onImageSelected" />
                </div>
                <div class="flex items-center gap-2 mt-2">
                  <button @click="triggerImageUpload" class="pm-mini-btn">{{ selectedPrompt.hasImage && !imageError ? '更换' : '上传' }}</button>
                  <button v-if="galleryTotal" type="button" class="pm-mini-btn" :class="{ 'is-active': coverPicking }" @click="startCoverPick">{{ coverPicking ? '取消选择' : '从图库选择' }}</button>
                  <button v-if="selectedPrompt.hasImage" @click="removeImage" class="pm-mini-btn pm-danger-text">删除</button>
                  <span v-if="uploadingImage" class="text-xs text-gray-400">上传中...</span>
                </div>
              </div>

              <div class="pm-meta-box">
                <div class="pm-meta-row">
                  <span class="pm-meta-label">类目</span>
                  <span class="pm-meta-value">{{ categoryName(selectedPrompt.categoryId) }}</span>
                </div>
                <div class="pm-meta-row">
                  <span class="pm-meta-label">类型</span>
                  <span class="pm-meta-value">{{ editForm.type === 'storyline' ? '故事线' : '普通 Prompt' }}</span>
                </div>
                <div v-if="editForm.type !== 'storyline'" class="pm-meta-row">
                  <span class="pm-meta-label">故事线</span>
                  <span class="pm-meta-value">{{ storylineName(editForm.storylineId) }}</span>
                </div>
                <div class="pm-meta-row">
                  <span class="pm-meta-label">创建</span>
                  <span class="pm-meta-value">{{ formatDate(selectedPrompt.createdAt) }}</span>
                </div>
                <div class="pm-meta-row">
                  <span class="pm-meta-label">更新</span>
                  <span class="pm-meta-value">{{ formatDate(selectedPrompt.updatedAt) }}</span>
                </div>
                <div v-if="activities[selectedPrompt.id]?.count" class="pm-meta-row">
                  <span class="pm-meta-label">使用</span>
                  <span class="pm-meta-value">{{ activities[selectedPrompt.id].count }} 次 · {{ formatDate(activities[selectedPrompt.id].lastUsedAt) }}</span>
                </div>
                <div v-if="hasUnsavedChanges" class="pm-unsaved-tag">有未保存的修改</div>
              </div>
            </div>

            <!-- 右：表单 -->
            <div class="space-y-4 min-w-0">
              <div>
                <label class="pm-field-label">标题</label>
                <input v-model="editForm.title" @input="onFormChange" class="pm-input" placeholder="输入 Prompt 标题" />
              </div>
              <div>
                <label class="pm-field-label">描述</label>
                <input v-model="editForm.description" @input="onFormChange" class="pm-input" placeholder="输入简短描述（可选）" />
              </div>
              <div class="pm-inline-field">
                <label class="pm-field-label">所属类目</label>
                <button v-if="editForm.type === 'storyline'" type="button" class="pm-help" data-help="变更类目会将整条故事线及其下属 Prompt 一起迁移，路线图与图片保持不变。" aria-label="查看类目说明" @mouseenter="openHelp" @mouseleave="scheduleHideHelp" @focus="openHelp" @blur="scheduleHideHelp">i</button>
                <button v-if="selectedPrompt.storylineId" type="button" class="pm-help" data-help="先在故事路线图中手动移除该 Prompt 的节点，才能保存为“无故事线”；保存后方可跨类目移动。" aria-label="查看移动说明" @mouseenter="openHelp" @mouseleave="scheduleHideHelp" @focus="openHelp" @blur="scheduleHideHelp">i</button>
                <select v-model="editForm.categoryId" :disabled="editForm.type !== 'storyline' && Boolean(selectedPrompt.storylineId)" @change="onFormChange" class="pm-input">
                  <option v-for="category in categories" :key="category.id" :value="category.id">{{ category.name }}</option>
                </select>
              </div>
              <div v-if="editForm.type !== 'storyline'" class="pm-inline-field">
                <label class="pm-field-label">所属故事线</label>
                <button v-if="editForm.categoryId !== selectedPrompt.categoryId" type="button" class="pm-help" data-help="请先保存类目迁移，再选择目标类目的故事线。" aria-label="查看故事线说明" @mouseenter="openHelp" @mouseleave="scheduleHideHelp" @focus="openHelp" @blur="scheduleHideHelp">i</button>
                <select v-model="editForm.storylineId" :disabled="editForm.categoryId !== selectedPrompt.categoryId" @change="onFormChange" class="pm-input">
                  <option value="">无故事线</option>
                  <option v-for="storyline in storylinesForCategory(editForm.categoryId)" :key="storyline.id" :value="storyline.id">{{ storyline.title }}</option>
                </select>
              </div>
              <div v-if="editForm.type !== 'storyline'" class="pm-variant-box">
                <div class="pm-variant-heading">
                  <div class="pm-variant-title">
                    <div><strong>Prompt 变体</strong><span>{{ selectedPrompt.variants?.length || 1 }} 个版本</span></div>
                    <button type="button" class="pm-help" data-help="不选变体时显示全部图库，封面由 Prompt 共用。" aria-label="查看变体说明" @mouseenter="openHelp" @mouseleave="scheduleHideHelp" @focus="openHelp" @blur="scheduleHideHelp">i</button>
                  </div>
                  <button type="button" :disabled="variantBusy" @click="createVariant">＋ 基于{{ selectedVariantId ? '当前' : '默认' }}创建</button>
                </div>
                <div class="pm-variant-tabs pm-scroll">
                  <button type="button" :class="{ 'is-selected': !selectedVariantId }" :disabled="variantBusy"
                    :aria-pressed="!selectedVariantId" @click="selectVariant('')">全部图库</button>
                  <button v-for="variant in selectedPrompt.variants || []" :key="variant.id" type="button"
                    :class="{ 'is-selected': selectedVariantId === variant.id }" :disabled="variantBusy"
                    :aria-pressed="selectedVariantId === variant.id" @click="selectVariant(selectedVariantId === variant.id ? '' : variant.id)">
                    {{ variant.name }}<span v-if="selectedPrompt.activeVariantId === variant.id" class="pm-variant-default">默认</span>
                  </button>
                </div>
                <div v-if="selectedVariant" class="pm-variant-details">
                  <label class="pm-field-label">变体名称</label>
                  <input v-model="editForm.variantName" @input="onFormChange" class="pm-input" placeholder="例如：暖色调微调" />
                  <div class="pm-variant-actions">
                    <button type="button" :disabled="variantBusy || selectedVariantIndex <= 0" title="将当前变体左移一位" @click="moveVariant(-1)">← 左移</button>
                    <button type="button" :disabled="variantBusy || selectedVariantIndex < 0 || selectedVariantIndex >= (selectedPrompt.variants?.length || 0) - 1" title="将当前变体右移一位" @click="moveVariant(1)">右移 →</button>
                    <button v-if="(selectedPrompt.variants?.length || 0) > 1" type="button" @click="openVariantCompare">对比变体</button>
                    <button v-if="selectedPrompt.activeVariantId !== selectedVariantId" type="button" :disabled="variantBusy" @click="activateVariant">设为默认</button>
                    <button v-if="(selectedPrompt.variants?.length || 0) > 1" type="button" class="is-danger" :disabled="variantBusy" @click="confirmDeleteVariant">删除此变体</button>
                  </div>
                </div>
                <p v-else class="pm-variant-hint">选择一个变体后，可查看和编辑对应的 Prompt 文字。</p>
              </div>
              <div v-if="editForm.type !== 'storyline' && selectedVariant">
                <div class="flex items-center justify-between mb-1.5">
                  <label class="pm-field-label !mb-0">当前变体内容</label>
                  <div class="flex items-center gap-2">
                    <button @click="copyPromptContent" class="pm-copy-btn" :class="{ 'pm-copied': justCopied }" title="复制 Prompt 内容">
                      <svg v-if="!justCopied" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                      </svg>
                      <svg v-else xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" />
                      </svg>
                      {{ justCopied ? '已复制' : '复制 prompt' }}
                    </button>
                    <span class="text-xs text-gray-400">{{ (editForm.content || '').length }} 字</span>
                  </div>
                </div>
                <textarea v-model="editForm.content" @input="onFormChange" rows="14" class="pm-textarea"
                  placeholder="输入具体的 Prompt 内容..." spellcheck="false"></textarea>
              </div>

              <div v-else-if="editForm.type === 'storyline'" class="pm-story-editor">
                <div>
                  <div class="flex items-center justify-between mb-1.5">
                    <div>
                      <label class="pm-field-label !mb-0">故事线说明</label>
                      <p class="mt-1 text-xs text-slate-400">记录整体背景、角色约束或路线用途；具体内容继续保存在各个 Prompt 中</p>
                    </div>
                    <button @click="copyPromptContent" class="pm-copy-btn" :class="{ 'pm-copied': justCopied }" title="复制完整故事线 Prompt">
                      <svg v-if="!justCopied" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                      </svg>
                      <svg v-else xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7" />
                      </svg>
                      {{ justCopied ? '已复制' : '复制完整故事线' }}
                    </button>
                  </div>
                  <textarea v-model="editForm.content" @input="onFormChange" rows="4" class="pm-textarea"
                    placeholder="例如：这条故事线的背景、主要角色、分支规则和使用场景……" spellcheck="false"></textarea>
                </div>
                <StorylineGraphEditor
                  :model-value="editForm.graph"
                  :prompts="storylineChildren(selectedPrompt.id)"
                  :categories="categories"
                  :current-prompt-id="selectedPrompt.id"
                  @update:model-value="updateStoryGraph"
                  @change="onFormChange"
                  @open-prompt="openGraphPrompt"
                />
                <div class="text-right text-xs text-gray-400">复制时会按照 DAG 关系合并 {{ editForm.graph.nodes.length }} 个 Prompt，约 {{ compiledPromptContent.length }} 字</div>
              </div>
            </div>
          </div>

          <!-- 图库区域 -->
          <div ref="gallerySection" class="px-5 pb-5"
            @dragover.prevent="onGalleryDragOver"
            @dragleave.prevent="onGalleryDragLeave"
            @drop.prevent="onGalleryDrop">
            <div v-if="galleryDragOver" class="pm-gallery-drop-overlay">
              <div class="pm-gallery-drop-hint">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 010 10H7z" />
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M15 13l-3-3m0 0l-3 3m3-3v12" />
                </svg>
                <p>释放上传图片</p>
              </div>
            </div>
            <div class="pm-gallery-header">
              <div class="flex items-center gap-2">
                <div class="pm-icon-chip-sm pm-grad-indigo">
                  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                  </svg>
                </div>
                <div>
                  <h3 class="pm-gallery-title">效果图库</h3>
                  <p class="pm-gallery-sub">{{ galleryTotal }} 张图片</p>
                </div>
              </div>
              <div class="flex items-center gap-2">
                <button v-if="galleryItems.length" type="button" class="pm-gallery-select-btn" :class="{ 'is-active': gallerySelecting }" @click="toggleGallerySelecting">
                  {{ gallerySelecting ? '退出多选' : '多选移动' }}
                </button>
                <button @click="triggerGalleryUpload" class="pm-gallery-add-btn">
                  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 4v16m8-8H4" />
                  </svg>
                  添加图片
                </button>
              </div>
              <input ref="galleryInput" type="file" accept="image/*" multiple class="hidden" @change="onGalleryFilesSelected" />
            </div>

            <div v-if="coverPicking" class="pm-gallery-selection-bar">
              <span>点击一张效果图，将其设为封面。先前的封面会被删除，图库原图保留。</span>
              <button type="button" @click="coverPicking = false">取消</button>
            </div>

            <div v-if="gallerySelecting" class="pm-gallery-selection-bar">
              <span>已选 {{ selectedGalleryItems.length }} 张</span>
              <button type="button" :disabled="!galleryItems.length" @click="toggleLoadedGallerySelection">{{ galleryItems.length && galleryItems.every(item => gallerySelection.has(item.name)) ? '取消本页选择' : '全选已加载' }}</button>
              <button type="button" :disabled="!selectedGalleryItems.length" @click="clearGallerySelection">清空</button>
              <button type="button" class="pm-gallery-batch-btn" :disabled="!selectedGalleryItems.length" @click="openMoveGalleryDialog(selectedGalleryItems)">批量移动</button>
            </div>

            <div v-if="selectedPrompt.type === 'standard'" class="pm-gallery-filters">
              <button type="button" :disabled="!selectedVariantId" :class="{ 'is-active': galleryFilter === 'current' }" @click="setGalleryFilter('current')">当前变体</button>
              <button type="button" :class="{ 'is-active': galleryFilter === 'all' }" @click="setGalleryFilter('all')">全部图片</button>
              <button type="button" :class="{ 'is-active': galleryFilter === 'unassigned' }" @click="setGalleryFilter('unassigned')">未关联</button>
              <span>新上传的图片{{ selectedVariantId ? '会关联当前变体' : '不会关联变体' }}</span>
            </div>

            <div v-if="galleryItems.length === 0 && !galleryLoading" class="pm-gallery-empty">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              <p>{{ galleryFilter === 'current' && selectedPrompt.type === 'standard' ? '当前变体暂无效果图' : '暂无效果图' }}</p>
              <span>{{ galleryFilter === 'current' && selectedPrompt.type === 'standard' ? '旧图片可在「未关联」或「全部图片」中查看' : '拖拽图片到此处、粘贴或点击「添加图片」上传' }}</span>
            </div>

            <!-- 横向优先的响应式图片网格 -->
            <VirtualList v-else :items="galleryItems" item-key="name" :estimate="240" :gap="8" :min-item-width="160" :max-columns="4"
              :reset-key="JSON.stringify([selectedPromptId, selectedVariantId, galleryFilter])" label="Prompt 效果图库" class="pm-gallery-grid">
              <template #default="{ item }">
              <div class="pm-gallery-card" :class="{ 'is-selected': gallerySelection.has(item.name), 'is-cover-target': coverPicking }">
                <div class="pm-gallery-card-img" @click="onGalleryCardClick(item)" @dblclick.stop="onGalleryImageDblClick(item)">
                  <img :src="galleryImageUrl(item.thumbnailUrl || item.url)" :alt="item.name" loading="lazy" decoding="async" />
                  <button v-if="gallerySelecting" type="button" class="pm-gallery-checkbox" role="checkbox" :aria-checked="gallerySelection.has(item.name)" :aria-label="`选择图片 ${item.name}`" @click.stop="toggleGallerySelection(item)">{{ gallerySelection.has(item.name) ? '✓' : '' }}</button>
                  <div v-if="!gallerySelecting" class="pm-gallery-card-overlay">
                    <button @click.stop="setGalleryImageAsCover(item)" @dblclick.stop class="pm-gallery-action" title="设为封面" aria-label="设为封面" :disabled="settingCoverName === item.name">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6.5A2.5 2.5 0 016.5 4h11A2.5 2.5 0 0120 6.5v11a2.5 2.5 0 01-2.5 2.5h-11A2.5 2.5 0 014 17.5v-11z" />
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 15l4.2-4.2a1.5 1.5 0 012.1 0L14 14.5l1.4-1.4a1.5 1.5 0 012.1 0L20 15.6" />
                      </svg>
                    </button>
                    <button @click.stop="openGalleryPreview(item)" @dblclick.stop class="pm-gallery-action" title="查看大图">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                      </svg>
                    </button>
                    <button @click.stop="openMoveGalleryDialog(item)" @dblclick.stop class="pm-gallery-action" title="移动到其他 Prompt" aria-label="移动图片">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 12h14m-5-5 5 5-5 5M4 5h7M4 19h7" />
                      </svg>
                    </button>
                    <button @click.stop="deleteGalleryImage(item)" @dblclick.stop class="pm-gallery-action pm-danger" title="删除">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                      </svg>
                    </button>
                  </div>
                </div>
                <select v-if="selectedPrompt.type === 'standard' && !gallerySelecting" class="pm-gallery-variant-select" :value="item.variantId || ''"
                  :aria-label="`关联图片 ${item.name} 的变体`" @change="setGalleryImageVariant(item, $event.target.value, $event)">
                  <option value="">未关联变体</option>
                  <option v-for="variant in selectedPrompt.variants || []" :key="variant.id" :value="variant.id">{{ variant.name }}</option>
                </select>
              </div>
              </template>
            </VirtualList>

            <!-- 加载更多 -->
            <div v-if="galleryHasMore" class="pm-gallery-load-more">
              <button @click="loadMoreGallery" :disabled="galleryLoading" class="pm-load-more-btn">
                <svg v-if="galleryLoading" class="animate-spin h-4 w-4" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
                </svg>
                {{ galleryLoading ? '加载中...' : '加载更多' }}
              </button>
            </div>
            <div v-if="galleryLoading && galleryItems.length === 0" class="pm-gallery-loading">
              <svg class="animate-spin h-6 w-6 text-indigo-500" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
              </svg>
            </div>
          </div>
        </div>
    </section>
    </div>
    </template>

    <!-- 图片预览弹窗 -->
    <div v-if="previewVisible" class="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-8" @click="previewVisible = false">
      <img :src="previewSrc" class="max-w-[92vw] max-h-[88vh] object-contain rounded-xl shadow-2xl" @click.stop />
      <div v-if="!previewShowingOriginal" class="absolute top-4 left-4 rounded-full bg-black/35 px-3 py-1.5 text-xs text-white/75">压缩预览</div>
      <button v-if="previewOriginalSrc && !previewShowingOriginal" @click.stop="showOriginalPreview"
        class="absolute top-4 right-16 rounded-full bg-white/15 px-4 py-2 text-sm font-medium text-white transition-all hover:bg-white/25">
        查看原图
      </button>
      <button @click="previewVisible = false" class="absolute top-4 right-4 w-10 h-10 bg-white/15 hover:bg-white/25 rounded-full flex items-center justify-center text-white transition-all">
        <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>

    <!-- 类目弹窗 -->
    <div v-if="categoryDialog.visible" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center" @click="categoryDialog.visible = false">
      <div class="pm-modal" @click.stop>
        <h3 class="pm-modal-title">{{ categoryDialog.targetId ? '编辑类目' : '添加类目' }}</h3>
        <label class="pm-field-label">类目名称</label>
        <input v-model="categoryDialog.name" ref="categoryInput" @keyup.enter="saveCategory" class="pm-input" placeholder="输入类目名称" />
        <div class="pm-modal-actions">
          <button @click="categoryDialog.visible = false" class="pm-btn-ghost">取消</button>
          <button @click="saveCategory" class="pm-btn-primary pm-grad-teal-bg">保存</button>
        </div>
      </div>
    </div>

    <!-- Prompt 弹窗 -->
    <div v-if="promptDialog.visible" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center" @click="promptDialog.visible = false">
      <div class="pm-modal pm-modal-lg" @click.stop>
        <h3 class="pm-modal-title">{{ promptDialog.targetId ? '编辑 Prompt' : '添加 Prompt' }}</h3>
        <div class="space-y-3">
          <div>
            <label class="pm-field-label">标题</label>
            <input v-model="promptDialog.title" ref="promptInput" @keyup.enter="savePromptDialog" class="pm-input" placeholder="输入 Prompt 标题" />
          </div>
          <div>
            <label class="pm-field-label">Prompt 类型</label>
            <div v-if="!promptDialog.targetId" class="pm-template-picker">
              <button type="button" :class="{ 'is-active': promptDialog.type === 'standard' }" @click="promptDialog.type = 'standard'">
                <span class="pm-template-icon">✦</span>
                <span><strong>普通 Prompt</strong><small>自由编写一段完整提示词</small></span>
              </button>
              <button type="button" :class="{ 'is-active pm-template-story-active': promptDialog.type === 'storyline' }" @click="promptDialog.type = 'storyline'">
                <span class="pm-template-icon pm-template-story-icon">◷</span>
                <span><strong>故事线</strong><small>用 DAG 卡片组织已有 Prompt 与剧情分支</small></span>
              </button>
            </div>
            <div v-else class="pm-template-readonly">
              <span>{{ promptDialog.type === 'storyline' ? '◷' : '✦' }}</span>
              {{ promptDialog.type === 'storyline' ? '故事线模板' : '普通 Prompt' }}
            </div>
          </div>
          <div v-if="promptDialog.type === 'standard'" class="pm-inline-field">
            <label class="pm-field-label">所属故事线</label>
            <button v-if="dialogStorylines.length === 0" type="button" class="pm-help" data-help="该类目暂无故事线，Prompt 可直接保存在类目下。" aria-label="查看故事线说明" @mouseenter="openHelp" @mouseleave="scheduleHideHelp" @focus="openHelp" @blur="scheduleHideHelp">i</button>
            <select v-model="promptDialog.storylineId" class="pm-input">
              <option value="">无故事线</option>
              <option v-for="storyline in dialogStorylines" :key="storyline.id" :value="storyline.id">{{ storyline.title }}</option>
            </select>
          </div>
          <div>
            <label class="pm-field-label">描述（可选）</label>
            <input v-model="promptDialog.description" class="pm-input" placeholder="输入简短描述" />
          </div>
          <div v-if="!promptDialog.targetId || promptDialog.type === 'storyline'">
            <label class="pm-field-label">{{ promptDialog.type === 'storyline' ? '故事线说明（可选）' : 'Prompt 内容（可选）' }}</label>
            <textarea v-model="promptDialog.content" rows="5" class="pm-textarea"
              :placeholder="promptDialog.type === 'storyline' ? '输入故事背景或路线用途，创建后再从现有 Prompt 中添加节点...' : '输入具体的 Prompt 内容...'"
              spellcheck="false"></textarea>
          </div>
        </div>
        <div class="pm-modal-actions">
          <button @click="promptDialog.visible = false" class="pm-btn-ghost">取消</button>
          <button @click="savePromptDialog" class="pm-btn-primary pm-grad-violet-bg">保存</button>
        </div>
      </div>
    </div>

    <!-- 图库图片移动弹窗 -->
    <div v-if="moveDialog.visible" class="pm-move-backdrop" @click="closeMoveGalleryDialog">
      <div class="pm-move-modal" role="dialog" aria-modal="true" aria-labelledby="pm-move-title" @click.stop>
        <div class="pm-move-heading">
          <div>
            <h3 id="pm-move-title">{{ moveDialog.items.length > 1 ? `批量移动 ${moveDialog.items.length} 张图片` : '移动图库图片' }}</h3>
            <p>选择目标 Prompt 和变体；跨 Prompt 时，原图、压缩图与缩略图会一并移动。</p>
          </div>
          <button type="button" aria-label="关闭" :disabled="moveDialog.busy" @click="closeMoveGalleryDialog">×</button>
        </div>
        <div class="pm-move-source">
          <img :src="galleryImageUrl(moveDialog.item?.thumbnailUrl || moveDialog.item?.url)" alt="待移动图片" />
          <div>
            <span>当前位置</span>
            <strong>{{ moveSourcePath }}</strong>
            <small :title="moveDialog.item?.name">{{ moveDialog.items.length > 1 ? `已选 ${moveDialog.items.length} 张，首张：${moveDialog.item?.name}` : moveDialog.item?.name }}</small>
          </div>
        </div>
        <div class="pm-move-fields">
          <label>目标类目
            <select v-model="moveDialog.categoryId" :disabled="moveDialog.busy" @change="onMoveCategoryChange">
              <option v-for="cat in categories" :key="cat.id" :value="cat.id">{{ cat.name }}</option>
            </select>
          </label>
          <label>目标故事线
            <select v-model="moveDialog.storylineId" :disabled="moveDialog.busy" @change="onMoveStorylineChange">
              <option value="">无故事线</option>
              <option v-for="storyline in moveStorylines" :key="storyline.id" :value="storyline.id">{{ storyline.title }}</option>
            </select>
          </label>
        </div>
        <div class="pm-move-target-head">
          <strong>选择目标 Prompt</strong>
          <span v-if="moveDialog.categoryId === moveSourceCategoryId && moveDialog.storylineId === moveSourceStorylineId">当前 Prompt 可用于变体间移动</span>
        </div>
        <input v-model="moveDialog.search" class="pm-input pm-move-search" placeholder="搜索目标 Prompt..." :disabled="moveDialog.busy" />
        <div class="pm-move-target-list pm-scroll">
          <button v-for="prompt in moveTargetPrompts" :key="prompt.id" type="button" class="pm-move-target"
            :class="{ 'is-selected': moveDialog.targetPromptId === prompt.id }"
            :disabled="moveDialog.busy" @click="selectMoveTargetPrompt(prompt)">
            <span class="pm-move-target-mark">✦</span>
            <span class="pm-move-target-name">{{ prompt.title }}<small v-if="prompt.id === moveDialog.sourcePromptId">（当前 Prompt）</small></span>
            <span class="pm-move-target-check">{{ moveDialog.targetPromptId === prompt.id ? '✓' : '' }}</span>
          </button>
          <p v-if="!moveTargetPrompts.length" class="pm-move-empty">{{ moveDialog.search ? '没有匹配的 Prompt' : '这里没有 Prompt，请切换故事线或类目' }}</p>
        </div>
        <label v-if="moveTargetPrompt" class="pm-move-variant">目标变体
          <select v-model="moveDialog.targetVariantId" :disabled="moveDialog.busy">
            <option value="">不关联变体（显示在“未关联”和“全部图片”）</option>
            <option v-for="variant in moveTargetPrompt.variants || []" :key="variant.id" :value="variant.id">{{ variant.name }}{{ variant.id === moveTargetPrompt.activeVariantId ? '（默认）' : '' }}</option>
          </select>
        </label>
        <div class="pm-move-actions">
          <button type="button" class="pm-btn-ghost" :disabled="moveDialog.busy" @click="closeMoveGalleryDialog">取消</button>
          <button type="button" class="pm-btn-primary pm-grad-violet-bg" :disabled="!canMoveGalleryImage || moveDialog.busy" @click="moveGalleryImage">
            {{ moveDialog.busy ? '移动中...' : '确认移动' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 变体文字对比 -->
    <div v-if="compareVisible" class="pm-compare-backdrop" @click="compareVisible = false">
      <div class="pm-compare-modal" role="dialog" aria-modal="true" aria-labelledby="pm-compare-title" @click.stop>
        <div class="pm-compare-heading">
          <div><h3 id="pm-compare-title">对比 Prompt 变体</h3><p>{{ selectedPrompt?.title }}</p></div>
          <button type="button" aria-label="关闭对比" @click="compareVisible = false">×</button>
        </div>
        <div class="pm-compare-grid">
          <section v-for="side in ['left', 'right']" :key="side" class="pm-compare-side">
            <select v-if="side === 'left'" v-model="compareLeftId" aria-label="左侧变体">
              <option v-for="variant in selectedPrompt?.variants || []" :key="variant.id" :value="variant.id">{{ variant.name }}</option>
            </select>
            <select v-else v-model="compareRightId" aria-label="右侧变体">
              <option v-for="variant in selectedPrompt?.variants || []" :key="variant.id" :value="variant.id">{{ variant.name }}</option>
            </select>
            <small>{{ (side === 'left' ? compareLeftVariant?.content : compareRightVariant?.content)?.length || 0 }} 字</small>
            <pre>{{ side === 'left' ? compareLeftVariant?.content : compareRightVariant?.content }}</pre>
          </section>
        </div>
      </div>
    </div>

    <dialog v-if="cleanup.visible" ref="cleanupDialogEl" class="pm-cleanup-dialog" aria-labelledby="pm-cleanup-title" aria-describedby="pm-cleanup-description" :aria-busy="cleanup.phase === 'scanning' || cleanup.phase === 'deleting'" @cancel.prevent="closeCleanup" @click="$event.target === $event.currentTarget && closeCleanup()">
      <div class="pm-cleanup-content">
        <header class="pm-cleanup-heading">
          <div>
            <h2 id="pm-cleanup-title">清理孤立文件</h2>
            <p id="pm-cleanup-description">扫描已不存在的 Prompt 对应的图片资源。请核对清单，确认删除后无法恢复。</p>
          </div>
          <button type="button" aria-label="关闭清理窗口" :disabled="cleanup.phase === 'deleting'" @click="closeCleanup">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" stroke-linecap="round" /></svg>
          </button>
        </header>
        <div class="pm-cleanup-body pm-scroll">
          <p v-if="cleanup.phase === 'scanning'" class="pm-cleanup-empty" role="status">正在扫描原图、图库、压缩图和缩略图…</p>
          <p v-else-if="cleanup.error" class="pm-cleanup-error" role="alert">{{ cleanup.error }}</p>
          <template v-else-if="cleanup.result">
            <p class="pm-cleanup-summary" role="status">已清理 {{ cleanup.result.deleted.length }} 项资源，释放 {{ formatCleanupBytes(cleanup.result.deletedBytes) }}。</p>
            <p v-if="!cleanup.result.failed.length && !cleanup.result.skipped.length">本次清理已完成。</p>
            <div v-if="cleanup.result.skipped.length || cleanup.result.failed.length" class="pm-cleanup-issues">
              <p>跳过 {{ cleanup.result.skipped.length }} 项，失败 {{ cleanup.result.failed.length }} 项。可重新扫描查看剩余文件。</p>
              <ul><li v-for="item in [...cleanup.result.skipped, ...cleanup.result.failed]" :key="item.path"><strong>{{ item.path }}</strong><span>{{ item.error }}</span></li></ul>
            </div>
          </template>
          <template v-else-if="cleanup.phase === 'ready' || cleanup.phase === 'deleting'">
            <p v-if="!cleanup.items.length" class="pm-cleanup-empty" role="status">未发现可清理的孤立文件。</p>
            <template v-else>
              <p class="pm-cleanup-summary" aria-live="polite">发现 {{ cleanup.items.length }} 个已不存在的 Prompt · {{ cleanup.fileCount }} 个文件 · 预计可释放 <strong>{{ formatCleanupBytes(cleanup.totalBytes) }}</strong></p>
              <div class="pm-cleanup-table-wrap" tabindex="0" aria-label="待清理文件清单，可横向滚动">
                <table class="pm-cleanup-table">
                  <thead><tr><th scope="col">Prompt ID</th><th scope="col">清理路径（data 下）</th><th scope="col">文件数</th><th scope="col">占用空间</th></tr></thead>
                  <tbody><tr v-for="item in cleanup.items" :key="item.promptId">
                    <th scope="row">{{ item.promptId }}</th>
                    <td><ul><li v-for="path in item.paths" :key="path.path">{{ path.path }}<span>{{ path.kind === 'directory' ? '文件夹' : '文件' }} · {{ formatCleanupBytes(path.bytes) }}</span></li></ul></td>
                    <td>{{ item.fileCount }}</td><td>{{ formatCleanupBytes(item.bytes) }}</td>
                  </tr></tbody>
                </table>
              </div>
            </template>
          </template>
          <div v-if="cleanup.warnings.length && !cleanup.result" class="pm-cleanup-issues">
            <p>有 {{ cleanup.warnings.length }} 项无法安全扫描，已跳过：</p>
            <ul><li v-for="(item, index) in cleanup.warnings" :key="index"><strong>{{ item.path }}</strong><span>{{ item.error }}</span></li></ul>
          </div>
        </div>
        <footer class="pm-cleanup-actions">
          <button type="button" class="pm-btn-ghost" :disabled="cleanup.phase === 'scanning' || cleanup.phase === 'deleting'" @click="scanCleanup">重新扫描</button>
          <button type="button" class="pm-btn-ghost" :disabled="cleanup.phase === 'deleting'" @click="closeCleanup">{{ cleanup.result ? '关闭' : '取消' }}</button>
          <button v-if="!cleanup.result" type="button" class="pm-cleanup-delete" :disabled="cleanup.phase !== 'ready' || !cleanup.items.length" @click="confirmCleanup">{{ cleanup.phase === 'deleting' ? '正在删除…' : `确认删除${cleanup.items.length ? `（${formatCleanupBytes(cleanup.totalBytes)}）` : ''}` }}</button>
        </footer>
      </div>
    </dialog>

    <!-- 统一确认弹窗（替代浏览器原生 confirm） -->
    <div v-if="confirmDialog.visible" class="pm-confirm-backdrop" @click="settleConfirm(false)">
      <div class="pm-confirm-modal" role="alertdialog" aria-modal="true" aria-labelledby="pm-confirm-title" @click.stop>
        <div class="pm-confirm-body">
          <div class="pm-confirm-icon" :class="`is-${confirmDialog.tone}`">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v4m0 4h.01M10.3 3.8 2.6 17.2A2 2 0 0 0 4.3 20h15.4a2 2 0 0 0 1.7-2.8L13.7 3.8a2 2 0 0 0-3.4 0Z" />
            </svg>
          </div>
          <div class="pm-confirm-copy">
            <h3 id="pm-confirm-title" class="pm-confirm-title">{{ confirmDialog.title }}</h3>
            <p class="pm-confirm-message">{{ confirmDialog.message }}</p>
          </div>
        </div>
        <div class="pm-confirm-actions">
          <button type="button" class="pm-btn-ghost" @click="settleConfirm(false)">取消</button>
          <button ref="confirmButton" type="button" class="pm-confirm-submit" :class="`is-${confirmDialog.tone}`" @click="settleConfirm(true)">
            {{ confirmDialog.confirmText }}
          </button>
        </div>
      </div>
    </div>

    <!-- 页面内消息提示（替代浏览器原生 alert） -->
    <Transition name="pm-notice">
      <div v-if="notice.visible" class="pm-notice" :class="`is-${notice.type}`" role="status" aria-live="polite">
        <svg v-if="notice.type === 'error'" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor">
          <circle cx="12" cy="12" r="9" stroke-width="2" />
          <path stroke-linecap="round" stroke-width="2" d="M12 8v5m0 3h.01" />
        </svg>
        <svg v-else-if="notice.type === 'success'" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor">
          <circle cx="12" cy="12" r="9" stroke-width="2" />
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="m8 12 2.5 2.5L16 9" />
        </svg>
        <svg v-else xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v4m0 4h.01M10.3 3.8 2.6 17.2A2 2 0 0 0 4.3 20h15.4a2 2 0 0 0 1.7-2.8L13.7 3.8a2 2 0 0 0-3.4 0Z" />
        </svg>
        <span>{{ notice.message }}</span>
        <button type="button" aria-label="关闭提示" @click="notice.visible = false">×</button>
      </div>
    </Transition>
    <div v-if="helpTip.visible" class="pm-help-pop" :class="{ 'is-above': helpTip.above }" role="tooltip" :style="{ top: `${helpTip.top}px`, left: `${helpTip.left}px` }">{{ helpTip.text }}</div>
  </div>
  </section>
</template>

<script setup>
import VirtualList from './VirtualList.vue'
import { createLatestRequest } from '../composables/latestRequest.js'
import { usePromptActivity } from '../composables/usePromptActivity.js'
import { ref, computed, reactive, watch, onMounted, onUnmounted, nextTick } from 'vue'
import StorylineGraphEditor from './StorylineGraphEditor.vue'
import { applyRouteQuery } from '../composables/useRouteSearch.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'

import { MEDIA_API_BASE } from '../api/client.js'

const workspaceEl = ref(null)
const promptSearchInput = ref(null)
useVisualHeight(workspaceEl)

const API_BASE = MEDIA_API_BASE
const ALL_CATEGORY_ID = '__all__'
const COLLAPSED_STORYLINES_KEY = 'prompt-manager-collapsed-storylines'

// ========== 类目数据 ==========
const categories = ref([])
const selectedCategoryId = ref(null)
const categoryQuery = ref('')
const categorySort = ref('default')

// ========== Prompt 数据 ==========
const prompts = ref([])
const { activities, activityError, pendingFavorites, syncActivity, toggleFavorite, recordUse, clearUsage } = usePromptActivity()
const activityFilter = ref('all')
const favoriteCount = computed(() => prompts.value.filter(p => activities.value[p.id]?.favorite).length)
const usageCount = computed(() => prompts.value.filter(p => activities.value[p.id]?.count).length)
const selectedPromptId = ref(null)
const batchSelecting = ref(false)
const batchSelection = ref(new Set())
const batchMove = reactive({ categoryId: '', busy: false, error: '' })
const selectedVariantId = ref('')
const variantBusy = ref(false)
const compareVisible = ref(false)
const compareLeftId = ref('')
const compareRightId = ref('')
const searchQuery = ref('')
const promptSort = ref('default')
const collapsedStorylineIds = ref(new Set())
const route = applyRouteQuery(searchQuery)
const PROMPT_BATCH_SIZE = 40
const promptListLimit = ref(PROMPT_BATCH_SIZE)
const cleanupButton = ref(null)
const cleanupDialogEl = ref(null)
const cleanupRequests = createLatestRequest()
const cleanup = reactive({ visible: false, phase: 'idle', scanId: '', items: [], totalBytes: 0, fileCount: 0, warnings: [], error: '', result: null })

const formatCleanupBytes = (bytes) => {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / 1024 ** index).toLocaleString('zh-CN', { maximumFractionDigits: index ? 2 : 0 })} ${units[index]}`
}

const openCleanup = async () => {
  if (cleanup.visible) return
  cleanup.visible = true
  cleanup.phase = 'scanning'
  await nextTick()
  cleanupDialogEl.value?.showModal()
  await scanCleanup()
}

const closeCleanup = () => {
  if (cleanup.phase === 'deleting') return
  cleanupRequests.cancel()
  cleanupDialogEl.value?.close()
  cleanup.visible = false
  nextTick(() => cleanupButton.value?.focus())
}

const scanCleanup = async () => {
  if (cleanup.phase === 'deleting') return
  const request = cleanupRequests.start()
  Object.assign(cleanup, { phase: 'scanning', scanId: '', items: [], totalBytes: 0, fileCount: 0, warnings: [], error: '', result: null })
  try {
    const res = await fetch(`${API_BASE}/api/prompts/orphan-assets/scan`, { method: 'POST', signal: request.signal })
    const data = await res.json()
    if (!request.isCurrent()) return
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '扫描失败，请重试')
    Object.assign(cleanup, { phase: 'ready', scanId: data.scanId, items: data.items, totalBytes: data.totalBytes, fileCount: data.fileCount, warnings: data.warnings })
  } catch (error) {
    if (request.isCurrent()) Object.assign(cleanup, { phase: 'error', error: error.message || '扫描失败，请重试' })
  }
}

const confirmCleanup = async () => {
  if (cleanup.phase !== 'ready' || !cleanup.scanId || !cleanup.items.length) return
  cleanup.phase = 'deleting'
  try {
    const res = await fetch(`${API_BASE}/api/prompts/orphan-assets/cleanup`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scanId: cleanup.scanId }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '清理失败，请重新扫描后重试')
    cleanup.result = data
    cleanup.phase = 'done'
  } catch (error) {
    cleanup.error = error.message || '清理失败，请重新扫描后重试'
    cleanup.phase = 'error'
  } finally {
    cleanup.scanId = ''
  }
}
const saving = ref(false)
const imageError = ref(false)

// 图片上传相关
const imageInput = ref(null)
const uploadingImage = ref(false)
const isDragOver = ref(false)
const previewVisible = ref(false)
const previewSrc = ref('')
const previewOriginalSrc = ref('')
const previewShowingOriginal = ref(false)

// 图库相关
const galleryInput = ref(null)
const gallerySection = ref(null)
const galleryItems = ref([])
const galleryTotal = ref(0)
const galleryPage = ref(1)
const galleryHasMore = ref(false)
const galleryLoading = ref(false)
const galleryUploading = ref(false)
const galleryDragOver = ref(false)
const galleryFilter = ref('all')
const gallerySelecting = ref(false)
const gallerySelection = ref(new Map())
const coverPicking = ref(false)
const settingCoverName = ref('')
const selectedGalleryItems = computed(() => [...gallerySelection.value.values()])
const GALLERY_PAGE_SIZE = 10
const galleryRequests = createLatestRequest()
let promptDisposed = false
const moveDialog = reactive({
  visible: false,
  item: null,
  items: [],
  sourcePromptId: '',
  categoryId: '',
  storylineId: '',
  targetPromptId: '',
  targetVariantId: '',
  search: '',
  busy: false,
})

// 拖拽排序状态
const dragState = reactive({
  draggingId: null,
  dropTargetId: null,
  dropPosition: null,
  saving: false,
})

// ========== 编辑表单 ==========
const editForm = reactive({
  categoryId: '',
  title: '',
  description: '',
  content: '',
  variantName: '',
  type: 'standard',
  storylineId: '',
  graph: { nodes: [], edges: [] }
})
const hasUnsavedChanges = ref(false)
const justCopied = ref(false)

// ========== 弹窗状态 ==========
const categoryDialog = reactive({ visible: false, targetId: null, name: '' })
const promptDialog = reactive({ visible: false, targetId: null, title: '', description: '', content: '', type: 'standard', storylineId: '' })
const categoryInput = ref(null)
const promptInput = ref(null)
const confirmButton = ref(null)
const confirmDialog = reactive({ visible: false, title: '', message: '', confirmText: '确认', tone: 'danger' })
const notice = reactive({ visible: false, message: '', type: 'error' })
const helpTip = reactive({ visible: false, text: '', top: 0, left: 0, above: true })
let confirmResolver = null
let noticeTimer = null
let helpHideTimer = null

const openHelp = (event) => {
  if (helpHideTimer) clearTimeout(helpHideTimer)
  const anchor = event.currentTarget
  const rect = anchor.getBoundingClientRect()
  const width = 240
  helpTip.text = anchor.dataset.help || ''
  helpTip.left = Math.max(8, Math.min(rect.left + rect.width / 2 - width / 2, window.innerWidth - width - 8))
  helpTip.above = rect.top > 88
  helpTip.top = helpTip.above ? rect.top - 8 : rect.bottom + 8
  helpTip.visible = true
}

const scheduleHideHelp = () => {
  if (helpHideTimer) clearTimeout(helpHideTimer)
  helpHideTimer = setTimeout(() => { helpTip.visible = false }, 80)
}

const hideHelp = () => {
  if (helpHideTimer) clearTimeout(helpHideTimer)
  helpTip.visible = false
}

const requestConfirm = ({ title = '请确认', message, confirmText = '确认', tone = 'danger' }) => new Promise(resolve => {
  if (confirmResolver) confirmResolver(false)
  confirmResolver = resolve
  Object.assign(confirmDialog, { visible: true, title, message, confirmText, tone })
  nextTick(() => confirmButton.value?.focus())
})

const settleConfirm = (accepted) => {
  if (!confirmDialog.visible) return
  confirmDialog.visible = false
  const resolve = confirmResolver
  confirmResolver = null
  resolve?.(accepted)
}

const showNotice = (message, type = 'error') => {
  if (noticeTimer) clearTimeout(noticeTimer)
  Object.assign(notice, { visible: true, message: message || '操作失败', type })
  noticeTimer = setTimeout(() => { notice.visible = false }, 3600)
}

// 调色板：为类目生成稳定颜色
const PALETTE = [
  '#14b8a6', '#8b5cf6', '#ec4899', '#f59e0b',
  '#06b6d4', '#6366f1', '#10b981', '#f43f5e',
]

const canCreatePrompt = computed(() => Boolean(selectedCategoryId.value && selectedCategoryId.value !== ALL_CATEGORY_ID))
const canReorderPrompts = computed(() => activityFilter.value === 'all' && canCreatePrompt.value && !searchQuery.value && !dragState.saving && !batchSelecting.value && promptSort.value === 'default')
const selectedCategory = computed(() => categories.value.find(category => category.id === selectedCategoryId.value) || null)
const selectedCategoryLabel = computed(() => {
  if (selectedCategoryId.value === ALL_CATEGORY_ID) return '全部分类'
  return selectedCategory.value?.name || '当前分类'
})
const categoryColor = (id) => {
  let h = 0
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0
  return PALETTE[h % PALETTE.length]
}

// 时间排序仅改变展示顺序；故事线分组和保存的手动顺序保持不变。
const comparePromptTime = (a, b, field, direction) => {
  const first = Date.parse(a[field])
  const second = Date.parse(b[field])
  if (!Number.isFinite(first)) return Number.isFinite(second) ? 1 : 0
  if (!Number.isFinite(second)) return -1
  return direction === 'asc' ? first - second : second - first
}

const sortPromptList = (items) => {
  const manualOrder = (a, b) => (a.order ?? 999999) - (b.order ?? 999999)
  if (promptSort.value === 'default') {
    return [...items].sort(selectedCategoryId.value === ALL_CATEGORY_ID
      ? (a, b) => comparePromptTime(a, b, 'updatedAt', 'desc')
      : manualOrder)
  }
  const [field, direction] = promptSort.value.split('-')
  return [...items].sort((a, b) => comparePromptTime(a, b, field, direction) || manualOrder(a, b))
}

// 选中类目下的 prompts
const currentPrompts = computed(() => {
  if (!selectedCategoryId.value) return []
  return sortPromptList(selectedCategoryId.value === ALL_CATEGORY_ID
    ? prompts.value
    : prompts.value.filter(p => p.categoryId === selectedCategoryId.value))
})

const filteredPrompts = computed(() => {
  let list = currentPrompts.value
  if (activityFilter.value === 'favorite') list = list.filter(p => activities.value[p.id]?.favorite)
  if (activityFilter.value === 'history') {
    list = list.filter(p => activities.value[p.id]?.count)
      .sort((a, b) => activities.value[b.id].lastUsedAt.localeCompare(activities.value[a.id].lastUsedAt))
  }
  if (!searchQuery.value) return list
  const q = searchQuery.value.toLowerCase()
  return list.filter(p => {
    const timelineText = (p.timeline || [])
      .map(item => `${item.time || ''} ${item.title || ''} ${item.content || ''}`)
      .join(' ')
      .toLowerCase()
    const graphText = (p.graph?.nodes || [])
      .map(node => prompts.value.find(item => item.id === node.promptId))
      .filter(Boolean)
      .map(item => `${item.title || ''} ${item.description || ''} ${item.content || ''}`)
      .join(' ')
      .toLowerCase()
    return p.title.toLowerCase().includes(q) ||
      (p.description || '').toLowerCase().includes(q) ||
      (p.content || '').toLowerCase().includes(q) ||
      (p.variants || []).some(variant =>
        (variant.name || '').toLowerCase().includes(q) || (variant.content || '').toLowerCase().includes(q)
      ) ||
      timelineText.includes(q) ||
      graphText.includes(q)
  })
})

const visiblePrompts = computed(() => selectedCategoryId.value === ALL_CATEGORY_ID
  ? filteredPrompts.value.slice(0, promptListLimit.value)
  : filteredPrompts.value)

const storylinesForCategory = (categoryId) => prompts.value
  .filter(prompt => prompt.categoryId === categoryId && prompt.type === 'storyline')
  .sort((a, b) => (a.order ?? 999999) - (b.order ?? 999999))

const storylineChildren = (storylineId) => prompts.value
  .filter(prompt => prompt.type !== 'storyline' && prompt.storylineId === storylineId)
  .sort((a, b) => (a.order ?? 999999) - (b.order ?? 999999))

const storylineName = (storylineId) => prompts.value.find(prompt => prompt.id === storylineId)?.title || '无故事线'

const moveSourcePrompt = computed(() => prompts.value.find(prompt => prompt.id === moveDialog.sourcePromptId) || null)
const moveSourceCategoryId = computed(() => moveSourcePrompt.value?.categoryId || '')
const moveSourceStorylineId = computed(() => moveSourcePrompt.value?.storylineId || '')
const moveSourcePath = computed(() => {
  const source = moveSourcePrompt.value
  if (!source) return ''
  const promptPath = `${categoryName(source.categoryId)} / ${source.type === 'storyline' ? '故事线' : storylineName(source.storylineId)} / ${source.title}`
  if (source.type === 'storyline' || moveDialog.items.length > 1) return promptPath
  const variant = source.variants?.find(item => item.id === moveDialog.item?.variantId)
  return `${promptPath} / ${variant?.name || '未关联变体'}`
})
const moveStorylines = computed(() => storylinesForCategory(moveDialog.categoryId))
const moveTargetPrompt = computed(() => prompts.value.find(prompt => prompt.id === moveDialog.targetPromptId) || null)
const canMoveGalleryImage = computed(() => Boolean(
  moveDialog.items.length && moveTargetPrompt.value && (
    moveDialog.targetPromptId !== moveDialog.sourcePromptId
    || moveDialog.items.some(item => moveDialog.targetVariantId !== (item.variantId || ''))
  )
))
const moveTargetPrompts = computed(() => {
  const query = moveDialog.search.trim().toLowerCase()
  return prompts.value
    .filter(prompt => prompt.type === 'standard'
      && prompt.categoryId === moveDialog.categoryId
      && (prompt.storylineId || '') === moveDialog.storylineId
      && (!query || prompt.title.toLowerCase().includes(query)))
    .sort((a, b) => (a.id === moveDialog.sourcePromptId ? -1 : b.id === moveDialog.sourcePromptId ? 1 : 0)
      || (a.order ?? 999999) - (b.order ?? 999999))
})

const dialogStorylines = computed(() => {
  const target = prompts.value.find(prompt => prompt.id === promptDialog.targetId)
  return storylinesForCategory(target?.categoryId || selectedCategoryId.value)
})

const promptGroups = computed(() => {
  if (activityFilter.value !== 'all') {
    return [{ id: '__activity__', storyline: null, children: filteredPrompts.value }]
  }
  const matchedIds = new Set(filteredPrompts.value.map(prompt => prompt.id))
  const categoryPrompts = currentPrompts.value
  const groups = categoryPrompts
    .filter(prompt => prompt.type === 'storyline')
    .map(storyline => {
      const allChildren = categoryPrompts.filter(prompt => prompt.type !== 'storyline' && prompt.storylineId === storyline.id)
      const children = searchQuery.value && !matchedIds.has(storyline.id)
        ? allChildren.filter(prompt => matchedIds.has(prompt.id))
        : allChildren
      return { id: storyline.id, storyline, children }
    })
    .filter(group => !searchQuery.value || matchedIds.has(group.storyline.id) || group.children.length)
  const orphans = categoryPrompts.filter(prompt =>
    prompt.type !== 'storyline' && !prompt.storylineId && (!searchQuery.value || matchedIds.has(prompt.id))
  )
  if (orphans.length) groups.push({ id: '__orphans__', storyline: null, children: orphans })
  return groups
})

const batchVisibleRoots = computed(() => promptGroups.value.flatMap(group => group.storyline ? [group.storyline] : group.children))
const batchSelectedItems = computed(() => prompts.value.filter(prompt => batchSelection.value.has(prompt.id)))
const batchIncludedItems = computed(() => prompts.value.filter(prompt => batchSelection.value.has(prompt.id) || batchSelection.value.has(prompt.storylineId)))
const batchIncludedCount = computed(() => batchIncludedItems.value.length)
const batchTargetCategories = computed(() => categories.value.filter(cat => cat.id !== selectedCategoryId.value))
const batchMovingCount = computed(() => batchMove.categoryId ? batchIncludedItems.value.filter(prompt => prompt.categoryId !== batchMove.categoryId).length : 0)
const someBatchVisibleSelected = computed(() => batchVisibleRoots.value.some(prompt => batchSelection.value.has(prompt.id)))
const allBatchVisibleSelected = computed(() => batchVisibleRoots.value.length > 0 && batchVisibleRoots.value.every(prompt => batchSelection.value.has(prompt.id)))

const toggleBatchSelection = () => {
  if (batchMove.busy || dragState.saving || saving.value) return
  if (hasUnsavedChanges.value) {
    showNotice('请先保存当前修改，再进行批量迁移', 'warning')
    return
  }
  batchSelecting.value = !batchSelecting.value
  batchSelection.value = new Set()
  batchMove.categoryId = ''
  batchMove.error = ''
  if (batchSelecting.value) selectedPromptId.value = null
}

const toggleBatchPrompt = (prompt) => {
  if (batchMove.busy) return
  if (prompt.storylineId) {
    showNotice('请勾选所属故事线整体迁移；单独迁移需先移出故事线', 'warning')
    return
  }
  const selection = new Set(batchSelection.value)
  if (selection.has(prompt.id)) selection.delete(prompt.id)
  else selection.add(prompt.id)
  batchSelection.value = selection
  batchMove.error = ''
}

const toggleBatchVisible = (checked) => {
  if (batchMove.busy) return
  const selection = new Set(batchSelection.value)
  batchVisibleRoots.value.forEach(prompt => checked ? selection.add(prompt.id) : selection.delete(prompt.id))
  batchSelection.value = selection
  batchMove.error = ''
}

const moveSelectedPrompts = async () => {
  if (batchMove.busy || !batchMovingCount.value) return
  batchMove.busy = true
  batchMove.error = ''
  try {
    const res = await fetch(`${API_BASE}/api/prompts/move-batch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ promptIds: [...batchSelection.value], categoryId: batchMove.categoryId }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '批量迁移失败，请重试')
    const moved = new Map(data.prompts.map(prompt => [prompt.id, prompt]))
    prompts.value = prompts.value.map(prompt => moved.has(prompt.id) ? { ...prompt, ...moved.get(prompt.id) } : prompt)
    batchSelection.value = new Set()
    showNotice(`已将 ${moved.size} 项迁移至「${categoryName(batchMove.categoryId)}」`, 'success')
  } catch (error) {
    batchMove.error = error.message || '批量迁移失败，请重试'
  } finally {
    batchMove.busy = false
  }
}

const isStoryCollapsed = (storylineId) => !searchQuery.value && collapsedStorylineIds.value.has(storylineId)

const toggleStoryline = (storylineId) => {
  if (searchQuery.value) return
  const next = new Set(collapsedStorylineIds.value)
  if (next.has(storylineId)) next.delete(storylineId)
  else next.add(storylineId)
  collapsedStorylineIds.value = next
  localStorage.setItem(COLLAPSED_STORYLINES_KEY, JSON.stringify([...next]))
}

const loadCollapsedStorylines = () => {
  try {
    const saved = JSON.parse(localStorage.getItem(COLLAPSED_STORYLINES_KEY) || '[]')
    collapsedStorylineIds.value = new Set(Array.isArray(saved) ? saved.filter(id => typeof id === 'string') : [])
  } catch {
    collapsedStorylineIds.value = new Set()
  }
}

const selectedPrompt = computed(() => {
  if (!selectedPromptId.value) return null
  return prompts.value.find(p => p.id === selectedPromptId.value) || null
})

const selectedVariant = computed(() => selectedPrompt.value?.variants?.find(item => item.id === selectedVariantId.value) || null)
const selectedVariantIndex = computed(() => selectedPrompt.value?.variants?.findIndex(item => item.id === selectedVariantId.value) ?? -1)
const compareLeftVariant = computed(() => selectedPrompt.value?.variants?.find(item => item.id === compareLeftId.value) || null)
const compareRightVariant = computed(() => selectedPrompt.value?.variants?.find(item => item.id === compareRightId.value) || null)

const compiledPromptContent = computed(() => {
  if (editForm.type !== 'storyline') return editForm.content || ''
  const sections = []
  if (editForm.content?.trim()) sections.push(`【故事线说明】\n${editForm.content.trim()}`)

  const graph = editForm.graph || { nodes: [], edges: [] }
  const nodeLabels = new Map()
  const nodeSections = graph.nodes.map((node, index) => {
    const prompt = prompts.value.find(item => item.id === node.promptId)
    const label = `P${index + 1}`
    nodeLabels.set(node.id, { label, title: prompt?.title || '失效 Prompt' })
    if (!prompt) return `【节点 ${label} · 失效 Prompt】\n内容不可用`
    return `【节点 ${label} · ${prompt.title}】\n${prompt.content || prompt.description || '暂无内容'}`
  })
  if (nodeSections.length) sections.push(`【Prompt 节点】\n${nodeSections.join('\n\n')}`)

  const relations = graph.edges.map(edge => {
    const source = nodeLabels.get(edge.source)
    const target = nodeLabels.get(edge.target)
    if (!source || !target) return null
    const branch = edge.label?.trim() ? ` --[${edge.label.trim()}]→ ` : ' → '
    return `${source.label} ${source.title}${branch}${target.label} ${target.title}`
  }).filter(Boolean)
  if (relations.length) {
    sections.push(`【路线关系】\n${relations.join('\n')}`)
  }
  return sections.join('\n\n')
})

const promptCount = (categoryId) => prompts.value.filter(p => p.categoryId === categoryId).length
const categoryName = (id) => categories.value.find(c => c.id === id)?.name || '未知'
const categoryInitial = (name) => (name || '类').trim().slice(0, 1) || '类'

const categorySummary = (categoryId) => {
  const items = prompts.value.filter(item => item.categoryId === categoryId)
  const storylines = items.filter(item => item.type === 'storyline').length
  const previews = [...items]
    .sort((a, b) => new Date(b.updatedAt || b.createdAt || 0) - new Date(a.updatedAt || a.createdAt || 0))
    .slice(0, 2)
    .map(item => item.title || '未命名')
  return { storylines, prompts: items.length - storylines, total: items.length, previews }
}

const categoryCards = computed(() => {
  const query = categoryQuery.value.trim().toLowerCase()
  const cards = categories.value
    .filter(category => !query || (category.name || '').toLowerCase().includes(query))
    .map(category => ({ category, ...categorySummary(category.id) }))
  if (categorySort.value === 'name') {
    cards.sort((a, b) => (a.category.name || '').localeCompare(b.category.name || '', 'zh'))
  } else if (categorySort.value === 'count') {
    cards.sort((a, b) => b.total - a.total || (a.category.name || '').localeCompare(b.category.name || '', 'zh'))
  }
  return cards
})

const formatDate = (iso) => {
  if (!iso) return ''
  const d = new Date(iso)
  if (isNaN(d.getTime())) return ''
  const month = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  const hour = String(d.getHours()).padStart(2, '0')
  const min = String(d.getMinutes()).padStart(2, '0')
  return `${month}-${day} ${hour}:${min}`
}

const imageVersion = (prompt) => encodeURIComponent(prompt.imageVersion || prompt.imageName || '1')
const thumbnailImageUrl = (prompt) => `${API_BASE}/api/prompts/${prompt.id}/thumbnail?v=${imageVersion(prompt)}`
const compressedImageUrl = (prompt) => `${API_BASE}/api/prompts/${prompt.id}/preview?v=${imageVersion(prompt)}`
const originalImageUrl = (prompt) => `${API_BASE}/api/prompts/${prompt.id}/image?v=${imageVersion(prompt)}`

// 图片加载失败处理
const onImgError = (prompt, ev) => {
  ev.target.style.display = 'none'
  prompt.hasImage = false
  if (prompt.id === selectedPromptId.value) imageError.value = true
}

// ========== 类目操作 ==========
const openCategoryDialog = (cat) => {
  categoryDialog.targetId = cat?.id || null
  categoryDialog.name = cat?.name || ''
  categoryDialog.visible = true
  nextTick(() => categoryInput.value?.focus())
}

const saveCategory = async () => {
  const name = categoryDialog.name.trim()
  if (!name) return
  try {
    if (categoryDialog.targetId) {
      const res = await fetch(`${API_BASE}/api/prompts/categories/${categoryDialog.targetId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || '更新失败')
      const idx = categories.value.findIndex(c => c.id === categoryDialog.targetId)
      if (idx >= 0) categories.value[idx] = data.category
    } else {
      const res = await fetch(`${API_BASE}/api/prompts/categories`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || '创建失败')
      categories.value.push(data.category)
      await selectCategory(data.category.id)
    }
    categoryDialog.visible = false
  } catch (e) {
    showNotice(e.message)
  }
}

const confirmDeleteCategory = async (cat) => {
  const count = promptCount(cat.id)
  const msg = count > 0
    ? `确定删除类目「${cat.name}」吗？该类目下的 ${count} 个 Prompt 及其图片也会被删除。`
    : `确定删除类目「${cat.name}」吗？`
  const accepted = await requestConfirm({
    title: '删除类目',
    message: msg,
    confirmText: '删除类目',
  })
  if (!accepted) return
  deleteCategory(cat.id)
}

const deleteCategory = async (categoryId) => {
  try {
    const res = await fetch(`${API_BASE}/api/prompts/categories/${categoryId}`, { method: 'DELETE' })
    if (!res.ok) {
      const data = await res.json()
      throw new Error(data.detail || '删除失败')
    }
    categories.value = categories.value.filter(c => c.id !== categoryId)
    prompts.value = prompts.value.filter(p => p.categoryId !== categoryId)
    if (selectedCategoryId.value === categoryId) {
      selectedCategoryId.value = null
      selectedPromptId.value = null
    }
  } catch (e) {
    showNotice(e.message)
  }
}

const selectCategory = async (categoryId, filter = 'all') => {
  if (batchMove.busy) return
  if (selectedCategoryId.value === categoryId) return
  if (hasUnsavedChanges.value) {
    const accepted = await requestConfirm({
      title: '放弃未保存的修改？',
      message: '切换类目后，当前尚未保存的 Prompt 修改将会丢失。',
      confirmText: '放弃修改',
      tone: 'warning',
    })
    if (!accepted) return
  }
  activityFilter.value = filter
  selectedCategoryId.value = categoryId
  selectedPromptId.value = null
  hasUnsavedChanges.value = false
  searchQuery.value = ''
}

// ========== Prompt 操作 ==========
const openPromptDialog = (prompt, storylineId = '') => {
  if (!prompt && !canCreatePrompt.value) return
  promptDialog.targetId = prompt?.id || null
  promptDialog.title = prompt?.title || ''
  promptDialog.description = prompt?.description || ''
  promptDialog.content = prompt?.content || ''
  promptDialog.type = prompt?.type || 'standard'
  promptDialog.storylineId = prompt?.storylineId || storylineId || ''
  promptDialog.visible = true
  nextTick(() => promptInput.value?.focus())
}

const savePromptDialog = async () => {
  const title = promptDialog.title.trim()
  if (!title) return
  try {
    if (promptDialog.targetId) {
      const res = await fetch(`${API_BASE}/api/prompts/${promptDialog.targetId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title,
          description: promptDialog.description,
          content: promptDialog.content,
          type: promptDialog.type,
          storylineId: promptDialog.type === 'standard' ? promptDialog.storylineId || null : null,
        }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || '更新失败')
      const idx = prompts.value.findIndex(p => p.id === promptDialog.targetId)
      if (idx >= 0) prompts.value[idx] = { ...prompts.value[idx], ...data.prompt }
      if (selectedPromptId.value === promptDialog.targetId) syncEditForm()
    } else {
      const res = await fetch(`${API_BASE}/api/prompts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          categoryId: selectedCategoryId.value,
          storylineId: promptDialog.type === 'standard' ? promptDialog.storylineId || null : null,
          title,
          description: promptDialog.description,
          content: promptDialog.content,
          type: promptDialog.type,
          timeline: [],
          graph: { nodes: [], edges: [] },
        }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || '创建失败')
      prompts.value.push(data.prompt)
      await selectPrompt(data.prompt)
    }
    promptDialog.visible = false
  } catch (e) {
    showNotice(e.message)
  }
}

const confirmDeletePrompt = async (prompt) => {
  const childCount = prompt.type === 'storyline' ? storylineChildren(prompt.id).length : 0
  const message = childCount
    ? `确定删除故事线「${prompt.title}」吗？其中的 ${childCount} 个 Prompt 也会被删除。`
    : `确定删除${prompt.type === 'storyline' ? '故事线' : ' Prompt'}「${prompt.title}」吗？`
  const accepted = await requestConfirm({
    title: prompt.type === 'storyline' ? '删除故事线' : '删除 Prompt',
    message,
    confirmText: prompt.type === 'storyline' ? '删除故事线' : '删除 Prompt',
  })
  if (!accepted) return
  deletePrompt(prompt.id)
}

const deletePrompt = async (promptId) => {
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${promptId}`, { method: 'DELETE' })
    if (!res.ok) {
      const data = await res.json()
      throw new Error(data.detail || '删除失败')
    }
    prompts.value = prompts.value.filter(p => p.id !== promptId && p.storylineId !== promptId)
    if (selectedPromptId.value === promptId) {
      selectedPromptId.value = null
      hasUnsavedChanges.value = false
    }
  } catch (e) {
    showNotice(e.message)
  }
}

const detailBusy = computed(() => saving.value || variantBusy.value || uploadingImage.value || galleryUploading.value || Boolean(settingCoverName.value) || moveDialog.busy)

const closePromptDetail = async () => {
  if (!selectedPrompt.value || detailBusy.value || confirmDialog.visible) return
  if (hasUnsavedChanges.value) {
    const accepted = await requestConfirm({
      title: '放弃未保存的修改？',
      message: '关闭编辑后，当前尚未保存的 Prompt 修改将会丢失。',
      confirmText: '放弃修改并关闭',
      tone: 'warning',
    })
    if (!accepted) return
  }
  selectedPromptId.value = null
  selectedVariantId.value = ''
  hasUnsavedChanges.value = false
  compareVisible.value = false
  previewVisible.value = false
  resetGallerySelection()
  galleryItems.value = []
  galleryTotal.value = 0
  galleryHasMore.value = false
  nextTick(() => promptSearchInput.value?.focus())
}

const selectPrompt = async (prompt) => {
  if (batchSelecting.value || batchMove.busy) return
  if (hasUnsavedChanges.value) {
    const accepted = await requestConfirm({
      title: '放弃未保存的修改？',
      message: '切换 Prompt 后，当前尚未保存的修改将会丢失。',
      confirmText: '放弃修改',
      tone: 'warning',
    })
    if (!accepted) return
  }
  selectedPromptId.value = prompt.id
  compareVisible.value = false
  const lastVariant = activities.value[prompt.id]?.variantId
  selectedVariantId.value = activityFilter.value === 'history' && prompt.variants?.some(v => v.id === lastVariant)
    ? lastVariant : ''
  galleryFilter.value = 'all'
  resetGallerySelection()
  imageError.value = false
  syncEditForm()
  // 加载该 prompt 的图库第一页
  galleryItems.value = []
  galleryTotal.value = 0
  galleryHasMore.value = false
  loadGallery(prompt.id, 1, false)
}

const syncEditForm = () => {
  if (!selectedPrompt.value) return
  if (selectedVariantId.value && selectedPrompt.value.type !== 'storyline' && !selectedPrompt.value.variants?.some(item => item.id === selectedVariantId.value)) {
    selectedVariantId.value = ''
  }
  editForm.title = selectedPrompt.value.title
  editForm.categoryId = selectedPrompt.value.categoryId
  editForm.description = selectedPrompt.value.description || ''
  editForm.content = selectedPrompt.value.type === 'storyline'
    ? selectedPrompt.value.content || ''
    : selectedVariant.value?.content ?? ''
  editForm.variantName = selectedVariant.value?.name || ''
  editForm.type = selectedPrompt.value.type || 'standard'
  editForm.storylineId = selectedPrompt.value.storylineId || ''
  editForm.graph = {
    nodes: (selectedPrompt.value.graph?.nodes || []).map(item => ({ ...item })),
    edges: (selectedPrompt.value.graph?.edges || []).map(item => ({ ...item }))
  }
  hasUnsavedChanges.value = false
}

const onFormChange = () => { hasUnsavedChanges.value = true }

const openVariantCompare = () => {
  if (hasUnsavedChanges.value) { showNotice('请先保存当前修改，再对比变体', 'warning'); return }
  const variants = selectedPrompt.value?.variants || []
  if (variants.length < 2) return
  compareLeftId.value = selectedVariantId.value
  compareRightId.value = selectedPrompt.value.activeVariantId === selectedVariantId.value
    ? variants.find(item => item.id !== selectedVariantId.value)?.id || ''
    : selectedPrompt.value.activeVariantId
  compareVisible.value = true
}

const selectVariant = async (variantId) => {
  if (variantId === selectedVariantId.value) return
  if (hasUnsavedChanges.value) {
    const accepted = await requestConfirm({
      title: '放弃未保存的修改？',
      message: '切换变体后，当前尚未保存的文字修改将会丢失。',
      confirmText: '放弃修改',
      tone: 'warning',
    })
    if (!accepted) return
  }
  selectedVariantId.value = variantId
  resetGallerySelection()
  syncEditForm()
  galleryFilter.value = variantId ? 'current' : 'all'
  galleryItems.value = []
  galleryTotal.value = 0
  loadGallery(selectedPromptId.value, 1, false)
}

const createVariant = async () => {
  if (!selectedPrompt.value || variantBusy.value) return
  if (hasUnsavedChanges.value) {
    showNotice('请先保存当前修改，再创建变体', 'warning')
    return
  }
  variantBusy.value = true
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/variants`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sourceVariantId: selectedVariantId.value }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '创建变体失败')
    const index = prompts.value.findIndex(prompt => prompt.id === selectedPromptId.value)
    if (index >= 0) prompts.value[index] = { ...prompts.value[index], ...data.prompt }
    selectedVariantId.value = data.variant.id
    syncEditForm()
    galleryFilter.value = 'current'
    galleryItems.value = []
    loadGallery(selectedPromptId.value, 1, false)
    showNotice('已创建变体，可直接修改内容', 'success')
  } catch (error) {
    showNotice(error.message)
  } finally {
    variantBusy.value = false
  }
}

const moveVariant = async (direction) => {
  const current = selectedPrompt.value
  const from = selectedVariantIndex.value
  const to = from + direction
  if (!current || variantBusy.value || from < 0 || to < 0 || to >= (current.variants?.length || 0)) return
  if (hasUnsavedChanges.value) { showNotice('请先保存当前修改，再调整变体顺序', 'warning'); return }
  const orderedIds = current.variants.map(variant => variant.id)
  orderedIds.splice(from, 1)
  orderedIds.splice(to, 0, selectedVariantId.value)
  variantBusy.value = true
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${current.id}/variants/reorder`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ orderedIds }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '调整变体顺序失败')
    const index = prompts.value.findIndex(prompt => prompt.id === current.id)
    if (index >= 0) prompts.value[index] = { ...prompts.value[index], ...data.prompt }
  } catch (error) {
    showNotice(error.message)
  } finally {
    variantBusy.value = false
  }
}

const activateVariant = async () => {
  if (!selectedPrompt.value || !selectedVariantId.value || variantBusy.value) return
  if (hasUnsavedChanges.value) { showNotice('请先保存当前变体，再设为默认', 'warning'); return }
  variantBusy.value = true
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/variants/${selectedVariantId.value}/activate`, { method: 'POST' })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '设置默认变体失败')
    const index = prompts.value.findIndex(prompt => prompt.id === selectedPromptId.value)
    if (index >= 0) prompts.value[index] = { ...prompts.value[index], ...data.prompt }
    showNotice('已设为默认变体', 'success')
  } catch (error) {
    showNotice(error.message)
  } finally {
    variantBusy.value = false
  }
}

const confirmDeleteVariant = async () => {
  if (!selectedPrompt.value || !selectedVariantId.value) return
  const linkedCount = Object.values(selectedPrompt.value.galleryVariants || {}).filter(id => id === selectedVariantId.value).length
  const accepted = await requestConfirm({
    title: '删除变体',
    message: `确定删除「${selectedVariant.value?.name || '当前变体'}」吗？${linkedCount ? `关联的 ${linkedCount} 张图片会保留在图库中，并变为未关联。` : '图库中的图片不会被删除。'}`,
    confirmText: '删除变体',
  })
  if (!accepted) return
  variantBusy.value = true
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/variants/${selectedVariantId.value}`, { method: 'DELETE' })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '删除变体失败')
    const index = prompts.value.findIndex(prompt => prompt.id === selectedPromptId.value)
    if (index >= 0) prompts.value[index] = { ...prompts.value[index], ...data.prompt }
    selectedVariantId.value = ''
    syncEditForm()
    galleryFilter.value = 'all'
    galleryItems.value = []
    loadGallery(selectedPromptId.value, 1, false)
    showNotice('变体已删除，图片仍保留在图库中', 'success')
  } catch (error) {
    showNotice(error.message)
  } finally {
    variantBusy.value = false
  }
}

const updateStoryGraph = (graph) => {
  editForm.graph = {
    nodes: (graph?.nodes || []).map(item => ({ ...item })),
    edges: (graph?.edges || []).map(item => ({ ...item }))
  }
}

const openGraphPrompt = (prompt) => {
  selectPrompt(prompt)
}

async function confirmClearUsage() {
  const accepted = await requestConfirm({
    title: '清空全部使用记录？',
    message: '所有设备的使用次数和最近复制记录都会清空。收藏、Prompt 和故事线会保留。',
    confirmText: '清空记录',
    tone: 'warning',
  })
  if (accepted) await clearUsage()
}

const copyPromptContent = async () => {
  const text = compiledPromptContent.value
  const promptId = selectedPromptId.value
  const variantId = selectedVariantId.value || null
  if (!text || !promptId) return
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    // Fallback for non-secure contexts
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    try {
      ta.select()
      if (!document.execCommand('copy')) throw new Error('copy')
    } catch {
      showNotice('复制失败，请检查剪贴板权限')
      return
    } finally {
      document.body.removeChild(ta)
    }
  }
  void recordUse(promptId, variantId)
  justCopied.value = true
  setTimeout(() => { justCopied.value = false }, 1800)
}

const savePrompt = async () => {
  if (!selectedPrompt.value || saving.value) return
  const title = editForm.title.trim()
  if (!title) { showNotice('标题不能为空', 'warning'); return }
  if (editForm.type === 'standard' && selectedVariantId.value && !editForm.variantName.trim()) {
    showNotice('变体名称不能为空', 'warning')
    return
  }
  const movingStoryline = editForm.type === 'storyline' && editForm.categoryId !== selectedPrompt.value.categoryId
  if (movingStoryline) {
    const childCount = storylineChildren(selectedPrompt.value.id).length
    const accepted = await requestConfirm({
      title: '迁移整个故事线？',
      message: `「${selectedPrompt.value.title}」及其下属 ${childCount} 个 Prompt 将一同移至「${categoryName(editForm.categoryId)}」。路线图、变体和图片会保留。`,
      confirmText: '确认迁移',
      tone: 'warning',
    })
    if (!accepted) return
  }
  saving.value = true
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        categoryId: editForm.categoryId,
        title,
        description: editForm.description,
        content: editForm.type === 'storyline' || selectedVariantId.value ? editForm.content : null,
        variantId: editForm.type === 'standard' && selectedVariantId.value ? selectedVariantId.value : null,
        variantName: editForm.type === 'standard' && selectedVariantId.value ? editForm.variantName.trim() : null,
        type: editForm.type,
        storylineId: editForm.type === 'standard' ? editForm.storylineId || null : null,
        timeline: [],
        graph: editForm.type === 'storyline' ? editForm.graph : { nodes: [], edges: [] },
      }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '保存失败')
    const idx = prompts.value.findIndex(p => p.id === selectedPrompt.value.id)
    if (idx >= 0) prompts.value[idx] = { ...prompts.value[idx], ...data.prompt }
    if (movingStoryline) await loadAllPrompts()
    if (data.prompt.categoryId !== selectedCategoryId.value && selectedCategoryId.value !== ALL_CATEGORY_ID) {
      selectedCategoryId.value = data.prompt.categoryId
      searchQuery.value = ''
    }
    syncEditForm()
  } catch (e) {
    showNotice(e.message)
  } finally {
    saving.value = false
  }
}

const copyContent = async () => {
  await copyPromptContent()
}

// ========== 图片操作 ==========
const triggerImageUpload = () => {
  imageInput.value?.click()
}

const onImageSelected = async (e) => {
  const file = e.target.files?.[0]
  if (file) await uploadImage(file)
  e.target.value = ''
}

const onImageDrop = async (e) => {
  isDragOver.value = false
  const file = e.dataTransfer?.files?.[0]
  if (file && file.type.startsWith('image/')) await uploadImage(file)
}

const onDragOver = () => { isDragOver.value = true }

const uploadImage = async (file) => {
  if (!selectedPrompt.value) return
  uploadingImage.value = true
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/image`, {
      method: 'POST',
      body: formData,
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '上传失败')
    const idx = prompts.value.findIndex(p => p.id === selectedPrompt.value.id)
    if (idx >= 0) {
      prompts.value[idx] = {
        ...prompts.value[idx],
        hasImage: true,
        imageName: data.imageName,
        imageVersion: data.imageVersion,
      }
    }
    imageError.value = false
  } catch (e) {
    showNotice(e.message)
  } finally {
    uploadingImage.value = false
  }
}

const removeImage = async () => {
  if (!selectedPrompt.value) return
  const accepted = await requestConfirm({
    title: '删除封面图片',
    message: '确定删除该效果图片吗？原图、压缩图和缩略图将一并删除。',
    confirmText: '删除图片',
  })
  if (!accepted) return
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/image`, { method: 'DELETE' })
    if (!res.ok) {
      const data = await res.json()
      throw new Error(data.detail || '删除失败')
    }
    const idx = prompts.value.findIndex(p => p.id === selectedPrompt.value.id)
    if (idx >= 0) {
      prompts.value[idx] = { ...prompts.value[idx], hasImage: false, imageName: undefined, imageVersion: undefined }
    }
    imageError.value = true
  } catch (e) {
    showNotice(e.message)
  }
}

const openPreview = () => {
  if (!selectedPrompt.value?.hasImage || imageError.value) return
  previewSrc.value = compressedImageUrl(selectedPrompt.value)
  previewOriginalSrc.value = originalImageUrl(selectedPrompt.value)
  previewShowingOriginal.value = false
  previewVisible.value = true
}

const showOriginalPreview = () => {
  if (!previewOriginalSrc.value) return
  previewSrc.value = previewOriginalSrc.value
  previewShowingOriginal.value = true
}

// ========== 图库操作 ==========
const galleryImageUrl = (url) => `${API_BASE}${url}`

const clearGallerySelection = () => { gallerySelection.value = new Map() }
const resetGallerySelection = () => { gallerySelecting.value = false; coverPicking.value = false; clearGallerySelection() }
const toggleGallerySelecting = () => {
  gallerySelecting.value = !gallerySelecting.value
  if (gallerySelecting.value) coverPicking.value = false
  if (!gallerySelecting.value) clearGallerySelection()
}
const startCoverPick = () => {
  if (coverPicking.value) {
    coverPicking.value = false
    return
  }
  gallerySelecting.value = false
  clearGallerySelection()
  coverPicking.value = true
  gallerySection.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
}
const onGalleryCardClick = (item) => {
  if (gallerySelecting.value) toggleGallerySelection(item)
  else if (coverPicking.value) setGalleryImageAsCover(item)
}
const setGalleryImageAsCover = async (item) => {
  if (!selectedPrompt.value || settingCoverName.value) return
  settingCoverName.value = item.name
  const hadCover = Boolean(selectedPrompt.value.hasImage)
  try {
    const accepted = await requestConfirm({
      title: '设为封面',
      message: hadCover
        ? '将使用这张效果图替换封面。先前的封面原图、压缩图和缩略图会被删除，效果图库中的原图会保留。'
        : '将使用这张效果图作为封面。效果图库中的原图会保留。',
      confirmText: '设为封面',
      tone: 'warning',
    })
    if (!accepted) return
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/gallery/${encodeURIComponent(item.name)}/cover`, {
      method: 'POST',
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '设置封面失败')
    const idx = prompts.value.findIndex(prompt => prompt.id === selectedPrompt.value.id)
    if (idx >= 0) {
      prompts.value[idx] = {
        ...prompts.value[idx],
        hasImage: true,
        imageName: data.imageName,
        imageVersion: data.imageVersion,
      }
    }
    imageError.value = false
    coverPicking.value = false
    showNotice(hadCover ? '已设为封面，先前的封面已删除' : '已设为封面', 'success')
  } catch (error) {
    showNotice(error.message)
  } finally {
    settingCoverName.value = ''
  }
}
const toggleGallerySelection = (item) => {
  const selection = new Map(gallerySelection.value)
  if (selection.has(item.name)) selection.delete(item.name)
  else selection.set(item.name, item)
  gallerySelection.value = selection
}
const toggleLoadedGallerySelection = () => {
  const selection = new Map(gallerySelection.value)
  if (galleryItems.value.every(item => selection.has(item.name))) {
    galleryItems.value.forEach(item => selection.delete(item.name))
  } else {
    galleryItems.value.forEach(item => selection.set(item.name, item))
  }
  gallerySelection.value = selection
}

const setGalleryFilter = (filter) => {
  if (galleryFilter.value === filter || !selectedPromptId.value || (filter === 'current' && !selectedVariantId.value)) return
  galleryFilter.value = filter
  clearGallerySelection()
  galleryItems.value = []
  galleryTotal.value = 0
  loadGallery(selectedPromptId.value, 1, false)
}

const setGalleryImageVariant = async (item, variantId, event) => {
  if (!selectedPrompt.value) return
  try {
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/gallery/${encodeURIComponent(item.name)}/variant`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ variantId: variantId || null }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '关联变体失败')
    const index = prompts.value.findIndex(prompt => prompt.id === selectedPromptId.value)
    if (index >= 0) {
      const links = { ...prompts.value[index].galleryVariants }
      if (variantId) links[item.name] = variantId
      else delete links[item.name]
      prompts.value[index] = { ...prompts.value[index], galleryVariants: links }
    }
    await loadGallery(selectedPromptId.value, 1, false)
    showNotice('图片关联已更新', 'success')
  } catch (error) {
    if (event?.target) event.target.value = item.variantId || ''
    showNotice(error.message)
  }
}

const openMoveGalleryDialog = (items) => {
  const source = selectedPrompt.value
  const selectedItems = Array.isArray(items) ? items : [items]
  if (!source || !selectedItems.length) return
  const item = selectedItems[0]
  Object.assign(moveDialog, {
    visible: true,
    item,
    items: [...selectedItems],
    sourcePromptId: source.id,
    categoryId: source.categoryId,
    storylineId: source.storylineId || '',
    targetPromptId: source.type === 'standard' ? source.id : '',
    targetVariantId: source.type === 'standard' && selectedItems.length === 1 ? item.variantId || '' : '',
    search: '',
    busy: false,
  })
}

const closeMoveGalleryDialog = () => {
  if (moveDialog.busy) return
  moveDialog.visible = false
}

const onMoveCategoryChange = () => {
  moveDialog.storylineId = ''
  moveDialog.targetPromptId = ''
  moveDialog.targetVariantId = ''
  moveDialog.search = ''
}

const onMoveStorylineChange = () => {
  moveDialog.targetPromptId = ''
  moveDialog.targetVariantId = ''
  moveDialog.search = ''
}

const selectMoveTargetPrompt = (prompt) => {
  moveDialog.targetPromptId = prompt.id
  moveDialog.targetVariantId = prompt.id === moveDialog.sourcePromptId && moveDialog.items.length === 1 ? moveDialog.item?.variantId || '' : ''
}

const moveGalleryImage = async () => {
  if (!moveDialog.items.length || !canMoveGalleryImage.value || moveDialog.busy) return
  const sourcePromptId = moveDialog.sourcePromptId
  const targetPromptId = moveDialog.targetPromptId
  const targetVariantId = moveDialog.targetVariantId || null
  const filename = moveDialog.item.name
  moveDialog.busy = true
  try {
    if (moveDialog.items.length > 1) {
      const res = await fetch(`${API_BASE}/api/prompts/${sourcePromptId}/gallery/move-batch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filenames: moveDialog.items.map(item => item.name), targetPromptId, targetVariantId }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || '批量移动失败')
      await loadAllPrompts()
      await loadGallery(sourcePromptId, 1, false)
      const failedNames = new Set(data.failed.map(item => item.name))
      gallerySelection.value = new Map(moveDialog.items.filter(item => failedNames.has(item.name)).map(item => [item.name, item]))
      if (!failedNames.size) resetGallerySelection()
      moveDialog.visible = false
      const summary = `已移动 ${data.moved.length} 张${data.skipped.length ? `，${data.skipped.length} 张未变化` : ''}${data.failed.length ? `，${data.failed.length} 张失败（仍保留选择）` : ''}`
      showNotice(summary, data.failed.length ? 'warning' : 'success')
      return
    }
    const res = await fetch(`${API_BASE}/api/prompts/${sourcePromptId}/gallery/${encodeURIComponent(filename)}/move`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ targetPromptId, targetVariantId }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '移动图片失败')
    const sourceIndex = prompts.value.findIndex(prompt => prompt.id === sourcePromptId)
    if (sourceIndex >= 0) {
      const links = { ...prompts.value[sourceIndex].galleryVariants }
      delete links[filename]
      if (sourcePromptId === targetPromptId && targetVariantId) links[filename] = targetVariantId
      prompts.value[sourceIndex] = { ...prompts.value[sourceIndex], galleryVariants: links }
    }
    if (sourcePromptId !== targetPromptId && targetVariantId) {
      const targetIndex = prompts.value.findIndex(prompt => prompt.id === targetPromptId)
      if (targetIndex >= 0) {
        const links = { ...prompts.value[targetIndex].galleryVariants, [data.image.name]: targetVariantId }
        prompts.value[targetIndex] = { ...prompts.value[targetIndex], galleryVariants: links }
      }
    }
    await loadGallery(sourcePromptId, 1, false)
    resetGallerySelection()
    moveDialog.visible = false
    showNotice(sourcePromptId === targetPromptId
      ? '图片已移动到目标变体'
      : targetVariantId ? '图片已移动到目标 Prompt 的指定变体' : '图片已移动到目标 Prompt 的全部图库', 'success')
  } catch (error) {
    showNotice(error.message)
  } finally {
    moveDialog.busy = false
  }
}

const loadGallery = async (promptId, page = 1, append = false) => {
  if (!promptId || promptDisposed || (append && (galleryLoading.value || !galleryHasMore.value))) return
  const request = galleryRequests.start()
  galleryLoading.value = true
  if (!append) { galleryHasMore.value = false; galleryPage.value = 1 }
  try {
    const filter = selectedPrompt.value?.type === 'standard'
      ? galleryFilter.value === 'current' ? selectedVariantId.value
        : galleryFilter.value === 'unassigned' ? '__unassigned__' : ''
      : ''
    const query = new URLSearchParams({ page: String(page), page_size: String(GALLERY_PAGE_SIZE) })
    if (filter) query.set('variantId', filter)
    const res = await fetch(`${API_BASE}/api/prompts/${promptId}/gallery?${query}`, { signal: request.signal })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '加载失败')
    if (!request.isCurrent() || selectedPromptId.value !== promptId || promptDisposed) return
    if (append) {
      galleryItems.value = [...galleryItems.value, ...data.items.filter(item => !galleryItems.value.some(existing => existing.name === item.name))]
    } else {
      galleryItems.value = data.items
    }
    galleryTotal.value = data.total
    galleryPage.value = data.page
    galleryHasMore.value = data.hasMore
  } catch (e) {
    if (request.isCurrent() && !promptDisposed && e.name !== 'AbortError') showNotice(e.message || '加载图库失败', 'error')
  } finally {
    if (request.isCurrent() && !promptDisposed) galleryLoading.value = false
  }
}

const loadMoreGallery = () => {
  if (!selectedPromptId.value) return
  loadGallery(selectedPromptId.value, galleryPage.value + 1, true)
}

const triggerGalleryUpload = () => {
  galleryInput.value?.click()
}

// 通用图库上传：接收 File 数组
const uploadGalleryFileList = async (files) => {
  if (!files.length || !selectedPrompt.value) return
  galleryUploading.value = true
  galleryLoading.value = true
  try {
    const formData = new FormData()
    files.forEach(f => formData.append('files', f))
    if (selectedPrompt.value.type === 'standard' && selectedVariantId.value) formData.append('variantId', selectedVariantId.value)
    const res = await fetch(`${API_BASE}/api/prompts/${selectedPrompt.value.id}/gallery`, {
      method: 'POST',
      body: formData,
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '上传失败')
    if (selectedPrompt.value.type === 'standard' && selectedVariantId.value && galleryFilter.value === 'unassigned') galleryFilter.value = 'current'
    await loadGallery(selectedPrompt.value.id, 1, false)
  } catch (e) {
    showNotice(e.message)
  } finally {
    galleryUploading.value = false
    galleryLoading.value = false
  }
}

const onGalleryFilesSelected = (e) => {
  const files = Array.from(e.target.files || [])
  e.target.value = ''
  uploadGalleryFileList(files)
}

// 图库区域拖拽上传
const onGalleryDragOver = (e) => {
  // 只对图片文件类型高亮
  if (e.dataTransfer?.types?.includes('Files') || e.dataTransfer?.types?.includes('text/uri-list')) {
    galleryDragOver.value = true
  }
}

const onGalleryDragLeave = (e) => {
  // 只在离开图库区域时关闭
  const rect = e.currentTarget.getBoundingClientRect()
  const x = e.clientX
  const y = e.clientY
  if (x <= rect.left || x >= rect.right || y <= rect.top || y >= rect.bottom) {
    galleryDragOver.value = false
  }
}

const onGalleryDrop = (e) => {
  galleryDragOver.value = false
  if (!selectedPrompt.value) return
  const files = Array.from(e.dataTransfer?.files || []).filter(f => f.type.startsWith('image/'))
  if (files.length) uploadGalleryFileList(files)
}

// 全局粘贴上传
const onPaste = (e) => {
  if (!selectedPrompt.value || moveDialog.visible) return
  const items = Array.from(e.clipboardData?.items || [])
  const imageFiles = []
  for (const item of items) {
    if (item.type.startsWith('image/')) {
      const file = item.getAsFile()
      if (file) imageFiles.push(file)
    }
  }
  if (imageFiles.length) {
    e.preventDefault()
    uploadGalleryFileList(imageFiles)
  }
}

const deleteGalleryImage = async (item) => {
  if (!selectedPrompt.value) return
  const accepted = await requestConfirm({
    title: '删除图库图片',
    message: '确定删除这张图库图片吗？原图、压缩图和缩略图将一并删除。',
    confirmText: '删除图片',
  })
  if (!accepted) return
  try {
    const res = await fetch(`${API_BASE}${item.url}`, { method: 'DELETE' })
    if (!res.ok) {
      const data = await res.json()
      throw new Error(data.detail || '删除失败')
    }
    galleryItems.value = galleryItems.value.filter(i => i.name !== item.name)
    galleryTotal.value = Math.max(0, galleryTotal.value - 1)
    const index = prompts.value.findIndex(prompt => prompt.id === selectedPromptId.value)
    if (index >= 0 && prompts.value[index].galleryVariants?.[item.name]) {
      const links = { ...prompts.value[index].galleryVariants }
      delete links[item.name]
      prompts.value[index] = { ...prompts.value[index], galleryVariants: links }
    }
  } catch (e) {
    showNotice(e.message)
  }
}

const onGalleryImageDblClick = (item) => {
  if (gallerySelecting.value || coverPicking.value) return
  openGalleryPreview(item)
}

const openGalleryPreview = (item) => {
  previewSrc.value = galleryImageUrl(item.previewUrl || item.url)
  previewOriginalSrc.value = galleryImageUrl(item.url)
  previewShowingOriginal.value = !item.previewUrl
  previewVisible.value = true
}

// ========== 拖拽排序 ==========

const clearDragState = () => {
  dragState.draggingId = null
  dragState.dropTargetId = null
  dragState.dropPosition = null
}

const onDragStart = (event, prompt) => {
  if (!canReorderPrompts.value || hasUnsavedChanges.value) {
    event.preventDefault()
    if (hasUnsavedChanges.value) showNotice('请先保存当前修改，再调整 Prompt 位置', 'warning')
    return
  }
  dragState.draggingId = prompt.id
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', prompt.id)
}

const onDragEnd = () => clearDragState()

const dropPositionFor = (event, target) => {
  const source = prompts.value.find(prompt => prompt.id === dragState.draggingId)
  if (!source || source.id === target.id || source.categoryId !== target.categoryId) return null
  if (source.type === 'storyline') {
    if (target.type !== 'storyline') return null
  } else if (target.type !== 'storyline' && !target.storylineId && source.storylineId) {
    return null
  }
  if (source.type !== 'storyline' && target.type === 'storyline') return 'inside'
  const bounds = event.currentTarget.getBoundingClientRect()
  return event.clientY < bounds.top + bounds.height / 2 ? 'before' : 'after'
}

const onDragOverCard = (event, target) => {
  const position = canReorderPrompts.value && dropPositionFor(event, target)
  if (!position) return
  event.preventDefault()
  event.dataTransfer.dropEffect = 'move'
  dragState.dropTargetId = target.id
  dragState.dropPosition = position
}

const onDragLeaveCard = (event) => {
  if (event.currentTarget.contains(event.relatedTarget)) return
  dragState.dropTargetId = null
  dragState.dropPosition = null
}

const onDropCard = async (event, target) => {
  const source = prompts.value.find(prompt => prompt.id === dragState.draggingId)
  const position = canReorderPrompts.value && dropPositionFor(event, target)
  clearDragState()
  if (!source || !position) return
  event.preventDefault()
  event.stopPropagation()

  const storylineId = source.type === 'storyline' ? null : target.type === 'storyline' ? target.id : target.storylineId
  const changingStoryline = source.type !== 'storyline' && source.storylineId !== storylineId
  if (changingStoryline) {
    const accepted = await requestConfirm({
      title: '移动 Prompt 到其他故事线？',
      message: `「${source.title}」将移动到「${storylineName(storylineId)}」。如果它已在原故事线的流程图中使用，相关节点和连线会移除。`,
      confirmText: '确认移动',
      tone: 'warning',
    })
    if (!accepted) return
  }

  const siblings = source.type === 'storyline'
    ? storylinesForCategory(source.categoryId)
    : storylineChildren(storylineId)
  const ordered = siblings.filter(prompt => prompt.id !== source.id)
  const targetIndex = position === 'inside' ? ordered.length : ordered.findIndex(prompt => prompt.id === target.id)
  if (targetIndex < 0) return
  ordered.splice(position === 'after' ? targetIndex + 1 : targetIndex, 0, source)
  const orderedIds = ordered.map(prompt => prompt.id)
  if (!changingStoryline && orderedIds.every((id, index) => id === siblings[index]?.id)) return

  dragState.saving = true
  try {
    if (changingStoryline) {
      const moveResponse = await fetch(`${API_BASE}/api/prompts/${source.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ storylineId }),
      })
      const moveData = await moveResponse.json()
      if (!moveResponse.ok) throw new Error(moveData.detail || '移动失败')
    }
    const reorderResponse = await fetch(`${API_BASE}/api/prompts/reorder`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        categoryId: selectedCategoryId.value,
        storylineId,
        orderedIds,
      }),
    })
    if (!reorderResponse.ok) {
      const reorderData = await reorderResponse.json()
      throw new Error(reorderData.detail || '保存排序失败')
    }
    if (changingStoryline) {
      // 后端还会从原故事线流程图移除该 Prompt 的节点，重新读取以同步两边数据。
      await loadAllPrompts()
      if (selectedPrompt.value) syncEditForm()
      if (collapsedStorylineIds.value.has(storylineId)) {
        const expanded = new Set(collapsedStorylineIds.value)
        expanded.delete(storylineId)
        collapsedStorylineIds.value = expanded
        localStorage.setItem(COLLAPSED_STORYLINES_KEY, JSON.stringify([...expanded]))
      }
    } else {
      const orderById = new Map(orderedIds.map((id, index) => [id, index]))
      prompts.value = prompts.value.map(prompt => orderById.has(prompt.id)
        ? { ...prompt, order: orderById.get(prompt.id) }
        : prompt)
    }
  } catch (error) {
    showNotice(error.message)
    await loadAllPrompts()
  } finally {
    dragState.saving = false
  }
}

// ========== 数据加载 ==========
const loadCategories = async () => {
  try {
    const res = await fetch(`${API_BASE}/api/prompts/categories`)
    const data = await res.json()
    categories.value = data.categories || []
  } catch (e) {
    console.error('加载类目失败:', e)
  }
}

const loadAllPrompts = async () => {
  try {
    const res = await fetch(`${API_BASE}/api/prompts`)
    const data = await res.json()
    prompts.value = data.prompts || []
  } catch (e) {
    console.error('加载 Prompt 失败:', e)
  }
}

const onKeydown = (event) => {
  if (cleanup.visible) return
  if (event.key === 'Escape' && helpTip.visible && !confirmDialog.visible && !moveDialog.visible && !compareVisible.value) {
    hideHelp()
    return
  }
  if (event.key === 'Escape' && confirmDialog.visible) {
    event.preventDefault()
    settleConfirm(false)
    return
  }
  if (moveDialog.visible) {
    if (event.key === 'Escape') {
      event.preventDefault()
      closeMoveGalleryDialog()
    }
    return
  }
  if (compareVisible.value) {
    if (event.key === 'Escape') { event.preventDefault(); compareVisible.value = false }
    return
  }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's' && selectedPrompt.value) {
    event.preventDefault()
    savePrompt()
  }
}

watch([selectedPromptId, selectedVariantId, galleryFilter], () => {
  galleryRequests.cancel()
  galleryLoading.value = false
}, { flush: 'sync' })
watch(selectedCategoryId, () => {
  hasUnsavedChanges.value = false
  batchSelecting.value = false
  batchSelection.value = new Set()
  batchMove.categoryId = ''
  batchMove.error = ''
})
watch([selectedCategoryId, searchQuery], () => { promptListLimit.value = PROMPT_BATCH_SIZE })

onMounted(async () => {
  document.addEventListener('scroll', hideHelp, true)
  loadCollapsedStorylines()
  await loadCategories()
  if (promptDisposed) return
  await loadAllPrompts()
  if (promptDisposed) return
  const promptId = route.query.id
  if (typeof promptId === 'string') {
    const found = prompts.value.find((item) => item.id === promptId)
    if (found) {
      selectedCategoryId.value = found.categoryId
      await selectPrompt(found)
    }
  }
  if (promptDisposed) return
  document.addEventListener('paste', onPaste)
  document.addEventListener('keydown', onKeydown)
})

onUnmounted(() => {
  promptDisposed = true
  cleanupRequests.cancel()
  if (helpHideTimer) clearTimeout(helpHideTimer)
  document.removeEventListener('scroll', hideHelp, true)
  galleryRequests.cancel()
  document.removeEventListener('paste', onPaste)
  document.removeEventListener('keydown', onKeydown)
  if (noticeTimer) clearTimeout(noticeTimer)
  if (confirmResolver) confirmResolver(false)
})
</script>

<style scoped>
.pm-shortcuts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.pm-star { flex-shrink: 0; width: 32px; height: 36px; color: var(--pm-muted); font-size: 19px; border-radius: 7px; }
.pm-star[aria-pressed=true] { color: #986004; }
.pm-star:hover { background: #f0eee0; }
.pm-sync-error { padding: 8px 16px; font-size: 14px; color: #8e3219; background: #fff5eb; }
.pm-sync-error button { text-decoration: underline; }
@media (max-width: 1000px) {
  .pm-shortcuts { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .pm-shortcuts > :first-child { grid-column: 1 / -1; }
  .pm-shortcuts .pm-cat-banner { padding: 10px; gap: 6px; }
  .pm-shortcuts .pm-cat-banner-copy strong { font-size: 15px; }
  .pm-shortcuts .pm-cat-banner-copy small, .pm-shortcuts .pm-cat-all-icon { display: none; }
}
/* 容器 */
.pm-workspace {
  --chrome: 3.25rem;
  display: flex;
  flex-direction: column;
  --pm-ink: #202330;
  --pm-muted: #686d7c;
  --pm-accent: #4f46e5;
  --pm-surface: #fff;
  --pm-line: #e6e7ed;
  --pm-active: #efedfc;
  color: var(--pm-ink);
  min-height: 560px;
  height: max(560px, calc(var(--visual-height, 100dvh) - var(--chrome)));
}

.pm-root {
  flex: 1 1 auto;
  min-height: 0;
  font-feature-settings: "cv11", "ss01";
}
.pm-root-categories, .pm-root-editor { display: flex; flex-direction: column; min-width: 0; }
.pm-category-panel { flex: 1 1 auto; min-height: 0; gap: 18px; padding: 20px 24px; }
.pm-category-toolbar { display: flex; align-items: center; gap: 10px; }
.pm-category-toolbar .pm-search { flex: 1 1 auto; min-width: 0; }
.pm-category-toolbar .pm-search input { height: 42px; }
.pm-category-sort {
  flex: 0 0 auto;
  height: 42px;
  padding: 0 10px;
  border: 1px solid var(--pm-line);
  border-radius: 8px;
  background: #f7f8fa;
  color: var(--pm-ink);
  font-size: 13px;
}
.pm-cat-banner {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  padding: 14px 16px;
  border: 1px solid var(--pm-line);
  border-radius: 12px;
  background: #f7f8fc;
  text-align: left;
  cursor: pointer;
  transition: background 0.18s, transform 0.18s, box-shadow 0.18s;
}
.pm-cat-banner:hover, .pm-cat-banner:focus-visible {
  background: var(--pm-active);
  border-color: #b8b4f8;
  box-shadow: 0 4px 16px #1719320b;
  outline: none;
}
.pm-cat-banner-copy { display: flex; flex: 1 1 auto; flex-direction: column; min-width: 0; gap: 3px; }
.pm-cat-banner-copy strong { font-size: 16px; font-weight: 600; color: var(--pm-ink); }
.pm-cat-banner-copy small { color: var(--pm-muted); font-size: 12px; }
.pm-category-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  align-content: start;
  gap: 16px;
  min-height: 0;
  overflow-y: auto;
  padding: 2px 2px 8px;
}
.pm-category-grid .pm-cat-item {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  min-height: 176px;
  margin: 0;
  padding: 16px 16px 14px;
  overflow: hidden;
  background: #fff;
  border: 1px solid var(--pm-line);
  border-radius: 12px;
  box-shadow: none;
}
.pm-category-grid .pm-cat-item:hover,
.pm-category-grid .pm-cat-item:focus-visible {
  background: #f7f7ff;
  border-color: #b8b4f8;
  box-shadow: 0 4px 16px #1719320b;
  transform: translateY(-2px);
}
.pm-category-grid .pm-cat-item:focus-visible { outline: 2px solid #8178ed; outline-offset: 3px; }
.pm-cat-band { position: absolute; top: 0; right: 0; left: 0; height: 4px; background: var(--pm-cat-color, #4f46e5); }
.pm-cat-card-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.pm-cat-mark {
  display: grid;
  width: 40px;
  height: 40px;
  place-items: center;
  border-radius: 10px;
  background: color-mix(in srgb, var(--pm-cat-color) 12%, white);
  color: color-mix(in srgb, var(--pm-cat-color) 72%, #202330);
  font-weight: 700;
  font-size: 18px;
}
.pm-category-grid .pm-cat-name {
  margin-top: 14px;
  font-size: 18px;
  font-weight: 600;
}
.pm-category-grid .pm-cat-count { margin-top: 6px; font-size: 12px; }
.pm-category-grid .pm-cat-item > * { min-width: 0; }
.pm-cat-preview { margin: auto 0 0; padding: 12px 0 0; list-style: none; }
.pm-cat-preview li, .pm-cat-empty-note {
  overflow: hidden;
  color: var(--pm-muted);
  font-size: 12px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pm-cat-empty-note { margin-top: auto; padding-top: 12px; }
@media (hover: none) {
  .pm-category-grid .pm-cat-item .pm-cat-actions { opacity: 1; }
}
.pm-category-grid .pm-cat-actions { opacity: 0; }
.pm-category-grid .pm-empty { grid-column: 1 / -1; }
.pm-cat-create {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  min-height: 176px;
  border: 1px dashed #b8b4f8;
  border-radius: 12px;
  background: transparent;
  color: #4f46e5;
  cursor: pointer;
  transition: background 0.18s, border-color 0.18s, transform 0.18s;
}
.pm-cat-create span { font-size: 22px; line-height: 1; }
.pm-cat-create strong { font-size: 14px; font-weight: 600; }
.pm-cat-create small { max-width: 16em; color: var(--pm-muted); font-size: 12px; text-align: center; }
.pm-cat-create:hover, .pm-cat-create:focus-visible {
  background: #f7f7ff;
  border-color: #8178ed;
  transform: translateY(-2px);
  outline: none;
}
.pm-category-bar {
  display: flex; align-items: center; gap: 10px;
  min-height: 54px;
  flex: 0 0 auto;
  padding: 0 4px 14px;
  color: #475569;
}
.pm-category-back {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 8px 11px;
  border-radius: 10px;
  color: #4f46e5;
  font-size: 13px;
  font-weight: 650;
}
.pm-category-back:hover { background: #eef2ff; }
.pm-category-back span { font-size: 18px; line-height: 1; }
.pm-category-divider { color: #cbd5e1; }
.pm-category-current { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; font-weight: 700; color: #334155; }
.pm-category-bar-actions { display: flex; gap: 6px; margin-left: auto; flex: 0 0 auto; }
.pm-category-bar-actions button { padding: 7px 10px; border-radius: 8px; color: #64748b; font-size: 12px; }
.pm-category-bar-actions button:hover { background: #eef2ff; color: #4f46e5; }
.pm-category-bar-actions button.is-danger:hover { background: #fff1f2; color: #e11d48; }
.pm-inner-panels { display: flex; flex: 1 1 auto; min-height: 0; min-width: 0; gap: 20px; }
.pm-inner-panels > .pm-panel { background: #fff; border-color: #e9eaf2; }
.pm-list-panel { width: 360px; min-width: 300px; }
.pm-detail-panel { min-width: 520px; }
@media (max-width: 940px) {
  .pm-root-editor { overflow-y: auto; }
  .pm-inner-panels { flex: 0 0 auto; flex-direction: column; gap: 14px; }
  .pm-list-panel { width: 100%; height: 360px; flex: 0 0 auto; }
  .pm-detail-panel { min-width: 0; min-height: 600px; }
}
@media (max-width: 760px) {
  .pm-category-toolbar { align-items: stretch; flex-direction: column; }
  .pm-category-grid { grid-template-columns: minmax(0, 1fr); }
  .pm-category-grid .pm-cat-item, .pm-cat-create { min-height: 148px; }
  .pm-category-bar-actions button { padding-inline: 6px; }
}

/* 面板通用 */
.pm-panel {
  background: rgba(255, 255, 255, 0.75);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid rgba(255, 255, 255, 0.6);
  border-radius: 22px;
  box-shadow: 0 10px 40px -12px rgba(31, 41, 55, 0.18), 0 4px 12px -4px rgba(31, 41, 55, 0.08);
  overflow: hidden;
}

.pm-panel-head {
  padding: 16px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: #fff;
}
.pm-panel-title { font-size: 15px; font-weight: 700; line-height: 1.2; }
.pm-panel-sub { font-size: 11.5px; opacity: 0.85; margin-top: 2px; }

/* 右侧详情工具栏 */
.pm-detail-head {
  display: flex;
  min-height: 72px;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 14px 18px;
  color: #fff;
}
.pm-detail-identity {
  display: flex;
  min-width: 0;
  flex: 1 1 auto;
  align-items: center;
  gap: 10px;
}
.pm-detail-identity > div:last-child { min-width: 0; }
.pm-detail-head .pm-panel-title,
.pm-detail-head .pm-panel-sub { color: #fff; }
.pm-detail-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 8px;
}

/* 渐变头 */
.pm-grad-teal { background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%); }
.pm-grad-violet { background: linear-gradient(135deg, #4338ca 0%, #6366f1 100%); }
.pm-grad-rose { background: linear-gradient(135deg, #334155 0%, #475569 100%); }
.pm-grad-teal-bg { background: linear-gradient(135deg, #2563eb 0%, #4f46e5 100%); }
.pm-grad-violet-bg { background: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%); }
.pm-grad-indigo { background: linear-gradient(135deg, #6366f1 0%, #818cf8 100%); }

/* 头部图标芯片 */
.pm-icon-chip {
  width: 32px; height: 32px;
  background: rgba(255, 255, 255, 0.22);
  border-radius: 9px;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.pm-icon-chip svg { width: 18px; height: 18px; }

/* 添加按钮 */
.pm-add-btn {
  width: 30px; height: 30px;
  border-radius: 9px;
  display: flex; align-items: center; justify-content: center;
  background: rgba(255, 255, 255, 0.22);
  transition: all 0.2s;
  flex-shrink: 0;
}
.pm-add-btn:hover:not(:disabled) { background: rgba(255, 255, 255, 0.36); transform: scale(1.05); }
.pm-add-btn:disabled { opacity: 0.35; cursor: not-allowed; }
.pm-add-btn svg { width: 16px; height: 16px; }

/* 空状态 */
.pm-empty {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 48px 16px; text-align: center; color: #9ca3af;
}
.pm-empty svg { width: 44px; height: 44px; margin-bottom: 10px; opacity: 0.45; }
.pm-empty p { font-size: 14px; font-weight: 500; color: #6b7280; }
.pm-empty span { font-size: 12px; margin-top: 4px; color: #9ca3af; }
.pm-empty-compact { padding: 26px 12px; }
.pm-empty-compact svg { width: 30px; height: 30px; }

/* 类目项 */
.pm-cat-item {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 12px;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.18s;
  margin-bottom: 4px;
  border: 1px solid transparent;
}
.pm-cat-item:hover { background: rgba(243, 244, 246, 0.7); }
.pm-cat-active {
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.1), rgba(79, 70, 229, 0.06));
  border-color: rgba(37, 99, 235, 0.25);
  box-shadow: 0 2px 8px -2px rgba(37, 99, 235, 0.16);
}
.pm-cat-all { margin-bottom: 9px; padding-block: 11px; }
.pm-cat-all-icon { display: grid; place-items: center; width: 26px; height: 26px; border-radius: 9px; color: #fff; background: linear-gradient(135deg, #2563eb, #6366f1); box-shadow: 0 5px 12px -5px rgba(37,99,235,.8); }
.pm-count-pill { min-width: 25px; padding: 3px 7px; border-radius: 999px; color: #475569; background: #eef2ff; font-size: 10px; font-weight: 800; text-align: center; }
.pm-cat-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.pm-cat-name { font-size: 13.5px; font-weight: 600; color: #1f2937; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pm-cat-count { font-size: 11px; color: #9ca3af; margin-top: 1px; }
.pm-cat-actions { display: flex; gap: 2px; opacity: 0; transition: opacity 0.18s; }
.pm-cat-item:hover .pm-cat-actions { opacity: 1; }

/* 图标按钮 */
.pm-icon-btn {
  width: 26px; height: 26px;
  border-radius: 7px;
  display: flex; align-items: center; justify-content: center;
  color: #9ca3af;
  transition: all 0.15s;
}
.pm-icon-btn svg { width: 14px; height: 14px; }
.pm-icon-btn:hover { background: rgba(0, 0, 0, 0.06); color: #6b7280; }
.pm-icon-btn.pm-danger:hover { background: rgba(244, 63, 94, 0.1); color: #e11d48; }

/* 搜索框 */
.pm-search {
  position: relative;
  display: flex; align-items: center;
}
.pm-search svg { position: absolute; left: 11px; width: 15px; height: 15px; color: #9ca3af; pointer-events: none; }
.pm-search input {
  width: 100%;
  padding: 8px 12px 8px 33px;
  font-size: 13px;
  background: rgba(243, 244, 246, 0.8);
  border: 1px solid rgba(229, 231, 235, 0.8);
  border-radius: 11px;
  transition: all 0.18s;
  outline: none;
}
.pm-search input:focus {
  background: #fff;
  border-color: #a855f7;
  box-shadow: 0 0 0 3px rgba(168, 85, 247, 0.12);
}

/* Prompt 卡片 */
.pm-card {
  display: flex; align-items: stretch; gap: 10px;
  padding: 10px;
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.2s;
  margin-bottom: 6px;
  border: 1px solid rgba(229, 231, 235, 0.6);
  background: rgba(255, 255, 255, 0.5);
}
.pm-card:hover { background: #fff; border-color: rgba(168, 85, 247, 0.3); transform: translateY(-1px); box-shadow: 0 6px 16px -6px rgba(168, 85, 247, 0.2); }
.pm-card-active {
  background: linear-gradient(135deg, rgba(168, 85, 247, 0.06), rgba(139, 92, 246, 0.04));
  border-color: rgba(168, 85, 247, 0.4);
  box-shadow: 0 4px 12px -4px rgba(168, 85, 247, 0.2);
}
.pm-card-thumb {
  width: 52px; height: 52px;
  border-radius: 10px;
  overflow: hidden;
  flex-shrink: 0;
  background: linear-gradient(135deg, #f3f4f6, #e5e7eb);
}
.pm-card-thumb img { width: 100%; height: 100%; object-fit: cover; }
.pm-card-thumb-ph { width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; color: #cbd5e1; }
.pm-card-thumb-ph svg { width: 22px; height: 22px; }
.pm-card-body { flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: center; }
.pm-card-title { font-size: 13.5px; font-weight: 600; color: #1f2937; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pm-card-desc { font-size: 11.5px; color: #9ca3af; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pm-card-meta { display: flex; align-items: center; gap: 6px; font-size: 10.5px; color: #b6bec9; margin-top: 4px; }
.pm-card-category { max-width: 90px; padding: 1px 5px; overflow: hidden; color: #4f46e5; background: #eef2ff; border-radius: 4px; text-overflow: ellipsis; white-space: nowrap; }
.pm-card-actions { display: flex; flex-direction: column; gap: 2px; opacity: 0; transition: opacity 0.18s; justify-content: center; }
.pm-card:hover .pm-card-actions { opacity: 1; }
.pm-story-group { margin-bottom: 10px; }
.pm-storyline-card { min-height: 66px; border-color: #ddd6fe; background: linear-gradient(135deg, #faf8ff, #f5f3ff); }
.pm-story-toggle { display: grid; width: 24px; height: 24px; flex: 0 0 auto; place-items: center; border-radius: 7px; color: #7c3aed; background: #ede9fe; transition: background .18s ease, transform .18s ease; }
.pm-story-toggle:hover:not(:disabled) { color: #fff; background: #7c3aed; }
.pm-story-toggle svg { width: 15px; height: 15px; transition: transform .18s ease; }
.pm-story-toggle.is-collapsed svg { transform: rotate(-90deg); }
.pm-story-toggle:disabled { cursor: default; opacity: .45; }
.pm-storyline-mark { display: grid; width: 34px; height: 34px; flex: 0 0 auto; place-items: center; border-radius: 11px; color: #fff; background: linear-gradient(135deg, #7c3aed, #4f46e5); font-size: 19px; box-shadow: 0 6px 14px -7px #6d28d9; }
.pm-story-add { display: grid; width: 25px; height: 25px; flex: 0 0 auto; place-items: center; border-radius: 8px; color: #6d28d9; background: #ede9fe; font-size: 17px; font-weight: 700; }
.pm-story-add:hover { color: #fff; background: #7c3aed; }
.pm-child-card { width: calc(100% - 18px); min-height: 65px; margin-left: 18px; }
.pm-tree-rail { align-self: stretch; width: 2px; flex: 0 0 auto; border-radius: 2px; background: linear-gradient(#c4b5fd, #e0e7ff); }
.pm-orphan-label { display: flex; align-items: center; justify-content: space-between; margin: 9px 4px 5px; padding: 7px 10px; border-radius: 9px; color: #64748b; background: #f1f5f9; font-size: 11px; font-weight: 700; }
.pm-orphan-label span { color: #94a3b8; }
.pm-head-tools { display: flex; align-items: center; gap: 8px; }
.pm-inline-field { display: flex; align-items: center; gap: 8px; }
.pm-inline-field .pm-field-label { flex: 0 0 auto; margin-bottom: 0; white-space: nowrap; }
.pm-inline-field .pm-input { flex: 1 1 auto; min-width: 0; }
.pm-help {
  display: inline-grid;
  width: 16px;
  height: 16px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 50%;
  color: #8a6230;
  background: #f6edd8;
  font-family: Georgia, 'Noto Serif SC', serif;
  font-size: 11px;
  font-style: italic;
  font-weight: 700;
  line-height: 1;
  cursor: help;
}
.pm-help:hover, .pm-help:focus-visible { color: #5c4318; background: #f3e4c4; }
.pm-help-pop {
  position: fixed;
  z-index: 80;
  width: 240px;
  padding: 8px 10px;
  border: 1px solid #e7d7b4;
  border-radius: 8px;
  background: #fffdf8;
  color: #5c4a2a;
  font-size: 12px;
  font-weight: 500;
  line-height: 1.5;
  box-shadow: 0 10px 24px -14px rgba(47, 73, 48, 0.5);
  pointer-events: none;
}
.pm-help-pop.is-above { transform: translateY(-100%); }
.pm-variant-title { display: flex; align-items: center; gap: 6px; min-width: 0; }
.pm-load-list-btn { display: block; margin: 10px auto 2px; padding: 7px 12px; color: #4f46e5; background: #eef2ff; border-radius: 10px; font-size: 11px; font-weight: 700; transition: .18s ease; }
.pm-load-list-btn:hover { background: #e0e7ff; }

/* 拖拽手柄 */
.pm-drag-handle {
  display: flex; align-items: center; justify-content: center;
  width: 20px; flex-shrink: 0;
  color: #d1d5db; cursor: grab;
  opacity: 0; transition: opacity 0.18s;
  padding: 0 2px;
}
.pm-drag-handle svg { width: 14px; height: 14px; }
.pm-drag-handle:active { cursor: grabbing; }
.pm-card:hover .pm-drag-handle { opacity: 0.7; }
.pm-drag-handle:hover { color: #8b5cf6; opacity: 1 !important; }

@media (max-width: 900px) {
  .pm-workspace { --chrome: 116px; }
}

/* 拖拽状态 */
.pm-card-dragging { opacity: 0.4 !important; transform: scale(0.98); }
.pm-card-drop-before { box-shadow: inset 0 3px #8b5cf6; }
.pm-card-drop-after { box-shadow: inset 0 -3px #8b5cf6; }
.pm-card-drop-inside { border-color: #8b5cf6; background: #ede9fe; box-shadow: 0 0 0 2px rgba(139, 92, 246, 0.22); }

/* 详情工具栏按钮 */
.pm-tool-btn {
  display: flex; align-items: center; gap: 5px;
  min-height: 36px; justify-content: center; white-space: nowrap;
  padding: 7px 12px;
  font-size: 13px; font-weight: 500;
  color: #fff;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 10px;
  transition: all 0.18s;
}
.pm-tool-btn:hover { background: rgba(255, 255, 255, 0.32); }
.pm-tool-btn:disabled { opacity: .5; cursor: not-allowed; }
.pm-tool-btn:disabled:hover { background: rgba(255, 255, 255, 0.2); }
.pm-tool-btn svg { width: 15px; height: 15px; }

.pm-save-btn {
  display: flex; align-items: center; gap: 5px;
  min-height: 36px; justify-content: center; white-space: nowrap;
  padding: 7px 14px;
  font-size: 13px; font-weight: 600;
  color: #e11d48;
  background: #fff;
  border-radius: 10px;
  transition: all 0.18s;
}
.pm-save-btn:hover:not(:disabled) { background: #fff1f2; box-shadow: 0 4px 12px -2px rgba(244, 63, 94, 0.25); }
.pm-save-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.pm-save-btn svg { width: 15px; height: 15px; }

/* 字段标签 */
.pm-field-label {
  display: block;
  font-size: 12px; font-weight: 600;
  color: #6b7280;
  margin-bottom: 6px;
  letter-spacing: 0.02em;
}

/* 输入框 */
.pm-input {
  width: 100%;
  padding: 9px 12px;
  font-size: 13.5px;
  color: #1f2937;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 11px;
  transition: all 0.18s;
  outline: none;
}
.pm-input:focus { border-color: #f43f5e; box-shadow: 0 0 0 3px rgba(244, 63, 94, 0.1); }

.pm-textarea {
  width: 100%;
  padding: 12px 14px;
  font-size: 13px;
  font-family: ui-monospace, "SF Mono", Monaco, Consolas, "Liberation Mono", monospace;
  color: #1f2937;
  background: #fafafa;
  border: 1px solid #e5e7eb;
  border-radius: 11px;
  transition: all 0.18s;
  outline: none;
  resize: vertical;
  line-height: 1.6;
}
.pm-textarea:focus { background: #fff; border-color: #f43f5e; box-shadow: 0 0 0 3px rgba(244, 63, 94, 0.1); }

/* 图片区域 */
.pm-image-area {
  position: relative;
  width: 100%;
  aspect-ratio: 1 / 1;
  border-radius: 14px;
  overflow: hidden;
  background: linear-gradient(135deg, #f9fafb, #f3f4f6);
  border: 2px dashed #e5e7eb;
  cursor: pointer;
  transition: all 0.2s;
}
.pm-image-area:hover { border-color: #f43f5e; background: linear-gradient(135deg, #fff1f2, #ffe4e6); }
.pm-image-area.pm-drag-over { border-color: #10b981; background: linear-gradient(135deg, #ecfdf5, #d1fae5); }
.pm-image-area img { width: 100%; height: 100%; object-fit: cover; }
.pm-expand-btn {
  position: absolute;
  top: 8px; right: 8px;
  width: 30px; height: 30px;
  background: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(8px);
  border-radius: 9px;
  display: flex; align-items: center; justify-content: center;
  color: #fff;
  opacity: 0;
  transition: all 0.18s;
}
.pm-image-area:hover .pm-expand-btn { opacity: 1; }
.pm-expand-btn:hover { background: rgba(0, 0, 0, 0.7); }
.pm-expand-btn svg { width: 15px; height: 15px; }
.pm-image-ph {
  position: absolute; inset: 0;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  color: #9ca3af; text-align: center; padding: 8px;
}
.pm-image-ph svg { width: 36px; height: 36px; margin-bottom: 8px; opacity: 0.5; }
.pm-image-ph p { font-size: 13px; font-weight: 500; color: #6b7280; }
.pm-image-ph span { font-size: 11px; color: #9ca3af; margin-top: 2px; }

.pm-mini-btn {
  padding: 5px 12px;
  font-size: 12px; font-weight: 500;
  color: #6b7280;
  background: #f3f4f6;
  border-radius: 8px;
  transition: all 0.15s;
}
.pm-mini-btn:hover { background: #e5e7eb; color: #1f2937; }
.pm-mini-btn.pm-danger-text { color: #e11d48; }
.pm-mini-btn.pm-danger-text:hover { background: rgba(244, 63, 94, 0.1); }

/* 元信息盒 */
.pm-meta-box {
  background: rgba(243, 244, 246, 0.6);
  border-radius: 12px;
  padding: 12px 14px;
  border: 1px solid rgba(229, 231, 235, 0.6);
}
.pm-meta-row { display: flex; justify-content: space-between; align-items: center; padding: 5px 0; font-size: 12px; }
.pm-meta-row + .pm-meta-row { border-top: 1px solid rgba(229, 231, 235, 0.5); }
.pm-meta-label { color: #9ca3af; }
.pm-meta-value { color: #374151; font-weight: 500; }
.pm-unsaved-tag {
  margin-top: 8px;
  font-size: 11px; font-weight: 600;
  color: #d97706;
  background: rgba(251, 191, 36, 0.15);
  padding: 4px 8px;
  border-radius: 6px;
  text-align: center;
}

/* 同一 Prompt 内的文字变体 */
.pm-variant-box { padding: 14px; border: 1px solid #ddd6fe; border-radius: 13px; background: #faf9ff; }
.pm-variant-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.pm-variant-heading strong { display: block; color: #312e81; font-size: 13px; }
.pm-variant-heading span { display: block; margin-top: 3px; color: #8b83b1; font-size: 11px; }
.pm-variant-heading > button { flex: 0 0 auto; padding: 7px 10px; color: #fff; background: #6366f1; border-radius: 8px; font-size: 11px; font-weight: 700; }
.pm-variant-heading > button:hover:not(:disabled) { background: #4f46e5; }
.pm-variant-heading > button:disabled { opacity: .5; }
.pm-variant-tabs { display: flex; gap: 7px; overflow-x: auto; padding: 12px 0 9px; }
.pm-variant-tabs > button { display: inline-flex; align-items: center; gap: 6px; flex: 0 0 auto; padding: 7px 9px; color: #6b6494; background: #fff; border: 1px solid #e9e5fa; border-radius: 8px; font-size: 11px; }
.pm-variant-tabs > button.is-selected { color: #4338ca; background: #eef2ff; border-color: #a5b4fc; font-weight: 700; }
.pm-variant-tabs > button:disabled { opacity: .5; cursor: not-allowed; }
.pm-variant-default { padding: 2px 5px; color: #047857; background: #d1fae5; border-radius: 5px; font-size: 10px; }
.pm-variant-hint { padding: 10px 0 2px; color: #8b83b1; font-size: 11px; }
.pm-variant-details .pm-field-label { margin-bottom: 5px; }
.pm-variant-actions { display: flex; flex-wrap: wrap; gap: 8px 12px; margin-top: 9px; }
.pm-variant-actions button { color: #4f46e5; font-size: 11px; font-weight: 700; }
.pm-variant-actions button.is-danger { color: #e11d48; }
.pm-variant-actions button:disabled { opacity: .5; }

.pm-compare-backdrop {
  position: fixed; inset: 0; z-index: 70;
  display: flex; align-items: center; justify-content: center;
  padding: 20px; background: rgba(15, 23, 42, .55);
  backdrop-filter: blur(5px);
}
.pm-compare-modal {
  display: flex; flex-direction: column; gap: 16px;
  width: min(100%, 1100px); max-height: min(85vh, 850px);
  padding: 22px; overflow: hidden; background: #fff;
  border-radius: 18px; box-shadow: 0 25px 60px -15px rgba(0, 0, 0, .3);
}
.pm-compare-heading { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }
.pm-compare-heading h3 { margin: 0; color: #1f2937; font-size: 17px; font-weight: 700; }
.pm-compare-heading p { margin: 4px 0 0; color: #9ca3af; font-size: 12px; }
.pm-compare-heading button { color: #6b7280; font-size: 26px; line-height: 1; }
.pm-compare-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; min-height: 0; overflow: auto; }
.pm-compare-side { display: flex; flex-direction: column; min-width: 0; min-height: 0; padding: 14px; border: 1px solid #e5e7eb; border-radius: 12px; background: #fafafa; }
.pm-compare-side select { width: 100%; padding: 8px 10px; border: 1px solid #d1d5db; border-radius: 8px; background: #fff; color: #374151; font-size: 13px; }
.pm-compare-side small { margin: 8px 0; color: #9ca3af; font-size: 11px; }
.pm-compare-side pre { flex: 1; min-height: 180px; margin: 0; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere; color: #374151; font: inherit; font-size: 13px; line-height: 1.7; }
@media (max-width: 640px) {
  .pm-compare-modal { max-height: 90vh; padding: 16px; }
  .pm-compare-grid { grid-template-columns: 1fr; }
}

/* 弹窗 */
.pm-modal {
  background: #fff;
  border-radius: 18px;
  box-shadow: 0 25px 60px -15px rgba(0, 0, 0, 0.3);
  padding: 24px;
  width: 380px;
}
.pm-modal-lg { width: 520px; }
.pm-modal-title { font-size: 17px; font-weight: 700; color: #1f2937; margin-bottom: 16px; }
.pm-modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 20px; }
.pm-btn-ghost {
  padding: 8px 16px; font-size: 13px; font-weight: 500;
  color: #6b7280; border-radius: 10px; transition: all 0.15s;
}
.pm-btn-ghost:hover { background: #f3f4f6; }
.pm-btn-primary {
  padding: 8px 18px; font-size: 13px; font-weight: 600;
  color: #fff; border-radius: 10px; transition: all 0.18s;
}
.pm-btn-primary:hover { box-shadow: 0 6px 16px -4px rgba(0, 0, 0, 0.2); transform: translateY(-1px); }
.pm-btn-primary:disabled { opacity: 0.5; cursor: not-allowed; box-shadow: none; transform: none; }

/* 图库图片移动 */
.pm-move-backdrop {
  position: fixed; inset: 0; z-index: 60;
  display: flex; align-items: center; justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.5);
  backdrop-filter: blur(5px);
}
.pm-move-modal {
  width: min(520px, calc(100vw - 32px));
  max-height: min(720px, calc(100vh - 32px));
  display: flex; flex-direction: column;
  overflow-x: hidden;
  overflow-y: auto;
  background: #fff;
  border-radius: 18px;
  box-shadow: 0 28px 70px -22px rgba(15, 23, 42, 0.5);
}
.pm-move-heading { display: flex; justify-content: space-between; gap: 14px; padding: 22px 24px 14px; }
.pm-move-heading h3 { color: #1e293b; font-size: 18px; font-weight: 750; }
.pm-move-heading p { margin-top: 5px; color: #64748b; font-size: 12px; line-height: 1.5; }
.pm-move-heading > button { align-self: flex-start; width: 28px; height: 28px; flex: 0 0 auto; color: #94a3b8; font-size: 22px; line-height: 1; border-radius: 8px; }
.pm-move-heading > button:hover:not(:disabled) { color: #475569; background: #f1f5f9; }
.pm-move-source { display: flex; gap: 12px; margin: 0 24px 18px; padding: 10px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; }
.pm-move-source img { width: 56px; height: 56px; flex: 0 0 auto; object-fit: cover; border-radius: 8px; background: #e2e8f0; }
.pm-move-source > div { display: flex; flex-direction: column; justify-content: center; min-width: 0; }
.pm-move-source span, .pm-move-source small { color: #94a3b8; font-size: 11px; }
.pm-move-source strong { overflow: hidden; color: #334155; font-size: 12px; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.pm-move-source small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pm-move-fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; padding: 0 24px; }
.pm-move-fields label { display: block; min-width: 0; color: #475569; font-size: 12px; font-weight: 700; }
.pm-move-fields select { display: block; width: 100%; margin-top: 6px; padding: 9px 10px; color: #334155; background: #fff; border: 1px solid #cbd5e1; border-radius: 9px; font-size: 12px; }
.pm-move-fields select:focus { outline: 2px solid #c7d2fe; border-color: #818cf8; }
.pm-move-target-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 19px 24px 9px; }
.pm-move-target-head strong { color: #334155; font-size: 12px; }
.pm-move-target-head span { color: #6366f1; font-size: 11px; }
.pm-move-search { width: auto; margin: 0 24px 10px; }
.pm-move-target-list { min-height: 90px; max-height: 230px; overflow-y: auto; margin: 0 24px; border: 1px solid #e2e8f0; border-radius: 10px; }
.pm-move-target { display: flex; align-items: center; gap: 9px; width: 100%; padding: 10px 12px; color: #475569; text-align: left; font-size: 12px; }
.pm-move-target + .pm-move-target { border-top: 1px solid #f1f5f9; }
.pm-move-target:hover:not(:disabled), .pm-move-target.is-selected { background: #eef2ff; color: #4338ca; }
.pm-move-target-mark { display: grid; width: 25px; height: 25px; flex: 0 0 auto; place-items: center; color: #6366f1; background: #e0e7ff; border-radius: 7px; }
.pm-move-target-name { min-width: 0; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pm-move-target-name small { color: #818cf8; font-size: 10px; }
.pm-move-target-check { width: 16px; color: #4f46e5; font-size: 16px; font-weight: 700; text-align: center; }
.pm-move-empty { padding: 28px 12px; color: #94a3b8; font-size: 12px; text-align: center; }
.pm-move-variant { display: block; margin: 14px 24px 0; color: #475569; font-size: 12px; font-weight: 700; }
.pm-move-variant select { display: block; width: 100%; margin-top: 6px; padding: 9px 10px; color: #334155; background: #fff; border: 1px solid #cbd5e1; border-radius: 9px; font-size: 12px; }
.pm-move-variant select:focus { outline: 2px solid #c7d2fe; border-color: #818cf8; }
.pm-move-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 18px; padding: 14px 24px 18px; border-top: 1px solid #f1f5f9; }
@media (max-width: 520px) { .pm-move-fields { grid-template-columns: minmax(0, 1fr); } }

/* 确认弹窗与页面提示 */
.pm-confirm-backdrop {
  position: fixed; inset: 0; z-index: 70;
  display: flex; align-items: center; justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.48);
  backdrop-filter: blur(5px);
}
.pm-confirm-modal {
  width: min(420px, calc(100vw - 32px));
  overflow: hidden;
  background: #fff;
  border: 1px solid rgba(226, 232, 240, 0.9);
  border-radius: 18px;
  box-shadow: 0 28px 70px -22px rgba(15, 23, 42, 0.5);
  animation: pm-confirm-in 0.18s ease-out;
}
.pm-confirm-body { display: flex; gap: 14px; padding: 24px 24px 18px; }
.pm-confirm-icon {
  width: 42px; height: 42px; flex: 0 0 42px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 13px;
}
.pm-confirm-icon svg { width: 22px; height: 22px; }
.pm-confirm-icon.is-danger { color: #dc2626; background: #fef2f2; }
.pm-confirm-icon.is-warning { color: #d97706; background: #fffbeb; }
.pm-confirm-copy { min-width: 0; padding-top: 1px; }
.pm-confirm-title { color: #172033; font-size: 17px; font-weight: 700; line-height: 1.4; }
.pm-confirm-message { margin-top: 7px; color: #64748b; font-size: 13px; line-height: 1.65; white-space: pre-line; }
.pm-confirm-actions {
  display: flex; justify-content: flex-end; gap: 9px;
  padding: 14px 24px 20px;
  border-top: 1px solid #f1f5f9;
}
.pm-confirm-submit {
  padding: 8px 17px;
  color: #fff; font-size: 13px; font-weight: 650;
  border-radius: 10px;
  transition: transform 0.15s, box-shadow 0.15s, background 0.15s;
}
.pm-confirm-submit.is-danger { background: #dc2626; }
.pm-confirm-submit.is-danger:hover { background: #b91c1c; box-shadow: 0 6px 16px -6px rgba(220, 38, 38, 0.65); }
.pm-confirm-submit.is-warning { background: #d97706; }
.pm-confirm-submit.is-warning:hover { background: #b45309; box-shadow: 0 6px 16px -6px rgba(217, 119, 6, 0.65); }
.pm-confirm-submit:hover { transform: translateY(-1px); }
.pm-confirm-submit:focus-visible { outline: 3px solid rgba(99, 102, 241, 0.22); outline-offset: 2px; }

.pm-notice {
  position: fixed; top: 20px; left: 50%; z-index: 80;
  transform: translateX(-50%);
  display: flex; align-items: center; gap: 9px;
  width: max-content; max-width: min(460px, calc(100vw - 32px));
  padding: 11px 12px 11px 14px;
  color: #334155; background: rgba(255, 255, 255, 0.98);
  border: 1px solid #e2e8f0; border-radius: 12px;
  box-shadow: 0 16px 35px -15px rgba(15, 23, 42, 0.45);
  font-size: 13px; line-height: 1.45;
}
.pm-notice > svg { width: 18px; height: 18px; flex: none; }
.pm-notice > span { min-width: 0; }
.pm-notice > button { width: 24px; height: 24px; margin-left: 4px; color: #94a3b8; font-size: 19px; line-height: 1; border-radius: 7px; }
.pm-notice > button:hover { color: #475569; background: #f1f5f9; }
.pm-notice.is-error { border-color: #fecaca; }
.pm-notice.is-error > svg { color: #dc2626; }
.pm-notice.is-warning { border-color: #fde68a; }
.pm-notice.is-warning > svg { color: #d97706; }
.pm-notice.is-success { border-color: #a7f3d0; }
.pm-notice.is-success > svg { color: #059669; }
.pm-notice-enter-active, .pm-notice-leave-active { transition: opacity 0.18s, transform 0.18s; }
.pm-notice-enter-from, .pm-notice-leave-to { opacity: 0; transform: translate(-50%, -10px); }
@keyframes pm-confirm-in {
  from { opacity: 0; transform: translateY(8px) scale(0.98); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

/* 图库小图标芯片 */
.pm-icon-chip-sm {
  width: 28px; height: 28px;
  border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
  color: #fff;
}
.pm-icon-chip-sm svg { width: 15px; height: 15px; }

/* 图库区域 */
.pm-gallery-header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(229, 231, 235, 0.7);
}
.pm-gallery-filters { display: flex; gap: 7px; flex-wrap: wrap; margin: 0 0 13px; }
.pm-gallery-filters button { padding: 6px 11px; color: #64748b; background: #f1f5f9; border-radius: 8px; font-size: 11px; font-weight: 650; }
.pm-gallery-filters button:hover { background: #e0e7ff; color: #4f46e5; }
.pm-gallery-filters button:disabled { opacity: .45; cursor: not-allowed; }
.pm-gallery-filters button:disabled:hover { color: #64748b; background: #f1f5f9; }
.pm-gallery-filters button.is-active { color: #fff; background: #6366f1; }
.pm-gallery-filters span { align-self: center; color: #94a3b8; font-size: 10.5px; }
.pm-gallery-title { font-size: 14px; font-weight: 700; color: #1f2937; }
.pm-gallery-sub { font-size: 11.5px; color: #9ca3af; margin-top: 1px; }

.pm-gallery-add-btn {
  display: flex; align-items: center; gap: 5px;
  padding: 7px 14px;
  font-size: 12.5px; font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #6366f1 0%, #818cf8 100%);
  border-radius: 10px;
  transition: all 0.18s;
}
.pm-gallery-add-btn:hover { box-shadow: 0 4px 12px -2px rgba(99, 102, 241, 0.4); transform: translateY(-1px); }
.pm-gallery-add-btn svg { width: 14px; height: 14px; }

.pm-gallery-empty {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 36px 16px; text-align: center; color: #9ca3af;
}
.pm-gallery-empty svg { width: 36px; height: 36px; margin-bottom: 8px; opacity: 0.45; }
.pm-gallery-empty p { font-size: 13px; font-weight: 500; color: #6b7280; }
.pm-gallery-empty span { font-size: 11.5px; margin-top: 3px; }

/* 横向优先排列，确保首行优先铺满，不让多栏布局按高度重新分列 */
.pm-gallery-grid {
  height: min(65vh, 640px);
  min-height: 240px;
}

.pm-gallery-card {
  min-width: 0;
  border-radius: 10px;
  overflow: hidden;
  background: #f9fafb;
  border: 1px solid rgba(229, 231, 235, 0.6);
  transition: all 0.2s;
}
.pm-gallery-card:hover { border-color: rgba(99, 102, 241, 0.3); box-shadow: 0 4px 12px -4px rgba(99, 102, 241, 0.2); }
.pm-gallery-card.is-selected { border-color: #6366f1; box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.2); }
.pm-gallery-select-btn { padding: 7px 11px; color: #4f46e5; background: #eef2ff; border: 1px solid #c7d2fe; border-radius: 8px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.pm-gallery-select-btn.is-active { color: #fff; background: #6366f1; border-color: #6366f1; }
.pm-gallery-selection-bar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 9px 0; color: #475569; font-size: 12px; }
.pm-gallery-selection-bar span { margin-right: auto; font-weight: 700; }
.pm-gallery-selection-bar button { padding: 6px 9px; color: #4f46e5; background: #eef2ff; border-radius: 7px; font-weight: 650; }
.pm-gallery-selection-bar button.pm-gallery-batch-btn { color: #fff; background: #6366f1; }
.pm-gallery-selection-bar button:disabled { opacity: 0.45; cursor: not-allowed; }
.pm-gallery-checkbox { position: absolute; z-index: 2; top: 8px; left: 8px; width: 25px; height: 25px; color: #fff; background: rgba(15, 23, 42, 0.55); border: 2px solid #fff; border-radius: 7px; font-size: 17px; line-height: 19px; text-align: center; }
.pm-gallery-card.is-selected .pm-gallery-checkbox { background: #6366f1; }
.pm-gallery-variant-select { display: block; width: 100%; padding: 6px 8px; color: #475569; background: #fff; border-top: 1px solid #e2e8f0; font-size: 11px; }
.pm-gallery-variant-select:focus { outline: 2px solid #c7d2fe; outline-offset: -2px; }

.pm-gallery-card-img {
  position: relative;
  cursor: pointer;
}
.pm-gallery-card-img img {
  display: block;
  width: 100%;
  height: auto;
}

.pm-gallery-card-overlay {
  position: absolute; inset: 0;
  background: linear-gradient(to top, rgba(0,0,0,0.5) 0%, transparent 50%);
  display: flex; align-items: flex-end; justify-content: flex-end;
  gap: 6px; padding: 10px;
  opacity: 0; transition: opacity 0.2s;
}
.pm-gallery-card:hover .pm-gallery-card-overlay { opacity: 1; }
.pm-gallery-card:focus-within .pm-gallery-card-overlay { opacity: 1; }
@media (hover: none) { .pm-gallery-card-overlay { opacity: 1; } }

.pm-gallery-action {
  width: 26px; height: 26px;
  background: rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(8px);
  border-radius: 7px;
  display: flex; align-items: center; justify-content: center;
  color: #fff; transition: all 0.15s;
}
.pm-gallery-action:hover { background: rgba(255, 255, 255, 0.35); }
.pm-gallery-action:disabled { opacity: 0.45; cursor: wait; }
.pm-gallery-action.pm-danger:hover { background: rgba(244, 63, 94, 0.6); }
.pm-gallery-card.is-cover-target { outline: 2px solid #6366f1; outline-offset: 2px; cursor: pointer; }
.pm-gallery-action svg { width: 12px; height: 12px; }

.pm-gallery-load-more {
  text-align: center;
  padding: 16px 0 4px;
}
.pm-load-more-btn {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 8px 20px;
  font-size: 13px; font-weight: 500;
  color: #6366f1;
  background: rgba(99, 102, 241, 0.08);
  border-radius: 10px;
  transition: all 0.18s;
}
.pm-load-more-btn:hover:not(:disabled) { background: rgba(99, 102, 241, 0.15); }
.pm-load-more-btn:disabled { opacity: 0.6; cursor: not-allowed; }

/* 复制按钮 */
.pm-copy-btn {
  display: inline-flex; align-items: center; gap: 4px;
  padding: 4px 10px;
  font-size: 12px; font-weight: 500;
  color: #6b7280;
  background: rgba(229, 231, 235, 0.5);
  border-radius: 8px;
  transition: all 0.18s;
}
.pm-copy-btn svg { width: 13px; height: 13px; }
.pm-copy-btn:hover { color: #6366f1; background: rgba(99, 102, 241, 0.1); }
.pm-copy-btn.pm-copied { color: #10b981; background: rgba(16, 185, 129, 0.12); }

.pm-gallery-loading {
  display: flex; justify-content: center;
  padding: 32px 0;
}

.pm-template-picker {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.pm-template-picker > button {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  padding: 12px;
  border: 1px solid #e5e7eb;
  border-radius: 13px;
  color: #64748b;
  background: #fff;
  text-align: left;
  transition: all 0.18s ease;
}
.pm-template-picker > button:hover { border-color: #c4b5fd; background: #fafafa; }
.pm-template-picker > button.is-active {
  color: #4f46e5;
  border-color: #818cf8;
  background: #eef2ff;
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1);
}
.pm-template-picker > button.pm-template-story-active {
  color: #7c3aed;
  border-color: #a78bfa;
  background: #f5f3ff;
}
.pm-template-icon {
  display: flex;
  width: 34px;
  height: 34px;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  background: rgba(255,255,255,0.85);
  font-size: 17px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}
.pm-template-story-icon { font-size: 20px; }
.pm-template-picker strong, .pm-template-picker small { display: block; }
.pm-template-picker strong { font-size: 13px; }
.pm-template-picker small { margin-top: 2px; color: #94a3b8; font-size: 11px; line-height: 1.4; }
.pm-template-readonly {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border: 1px solid #ede9fe;
  border-radius: 11px;
  color: #7c3aed;
  background: #f5f3ff;
  font-size: 13px;
  font-weight: 700;
}

/* 故事线路线图编辑器 */
.pm-story-editor { display: flex; flex-direction: column; gap: 18px; }

@media (max-width: 720px) {
  .pm-template-picker { grid-template-columns: 1fr; }
}

/* 图库拖拽上传覆盖层 */
.pm-gallery-drop-overlay {
  position: relative;
  border: 2.5px dashed #818cf8;
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.06), rgba(129, 140, 248, 0.04));
  margin: -4px -4px 8px;
  padding: 4px;
}
.pm-gallery-drop-hint {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 32px 16px;
  color: #6366f1;
  text-align: center;
  pointer-events: none;
}
.pm-gallery-drop-hint svg { width: 40px; height: 40px; margin-bottom: 8px; opacity: 0.7; }
.pm-gallery-drop-hint p { font-size: 14px; font-weight: 600; }

/* 滚动条 */
.pm-scroll::-webkit-scrollbar { width: 6px; height: 6px; }
.pm-scroll::-webkit-scrollbar-track { background: transparent; }
.pm-scroll::-webkit-scrollbar-thumb { background: rgba(156, 163, 175, 0.4); border-radius: 3px; }
.pm-scroll::-webkit-scrollbar-thumb:hover { background: rgba(156, 163, 175, 0.6); }

/* Library actions and panels */
.pm-library-header { display: flex; flex-shrink: 0; align-items: center; justify-content: space-between; gap: 16px; padding: 0 2px 18px; }
.pm-library-heading { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; }
.pm-library-heading h1 { font-size: 28px; font-weight: 750; color: var(--pm-ink); }
.pm-library-heading > span { padding: 2px 8px; border-radius: 6px; background: #eaeaf3; color: #5d6273; font-size: 13px; font-weight: 600; }
.pm-library-create { display: flex; align-items: center; gap: 6px; padding: 9px 16px; min-height: 42px; border-radius: 8px; font-weight: 600; background: var(--pm-accent); color: white; font-size: 14px; white-space: nowrap; }
.pm-library-create:hover { background: #4338ca; }
.pm-library-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 10px; }
.pm-cleanup-trigger { display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 9px 14px; border: 1px solid var(--pm-line); min-height: 42px; border-radius: 8px; font-weight: 600; background: var(--pm-surface); color: var(--pm-accent); font-size: 14px; white-space: nowrap; }
.pm-cleanup-trigger:hover { background: var(--pm-active); border-color: #b8b4f8; }
.pm-cleanup-trigger svg { width: 17px; height: 17px; }
.pm-cleanup-dialog { width: min(860px, calc(100vw - 32px)); max-height: calc(100dvh - 40px); margin: auto; padding: 0; border: 1px solid var(--pm-line); border-radius: 14px; background: var(--pm-surface); color: var(--pm-ink); overflow: hidden; }
.pm-cleanup-dialog::backdrop { background: #17193280; }
.pm-cleanup-content { display: flex; flex-direction: column; max-height: calc(100dvh - 42px); }
.pm-cleanup-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding: 22px 24px 18px; border-bottom: 1px solid var(--pm-line); }
.pm-cleanup-heading h2 { margin: 0 0 8px; font-size: 20px; font-weight: 650; }
.pm-cleanup-heading p { max-width: 65ch; margin: 0; color: var(--pm-muted); font-size: 13px; line-height: 1.65; }
.pm-cleanup-heading > button { display: grid; flex: 0 0 auto; place-items: center; width: 32px; height: 32px; border-radius: 8px; }
.pm-cleanup-heading > button:hover:not(:disabled) { background: var(--pm-active); }
.pm-cleanup-heading svg { width: 20px; height: 20px; }
.pm-cleanup-body { min-height: 0; padding: 20px 24px; overflow: auto; font-size: 14px; }
.pm-cleanup-summary { margin: 0 0 18px; line-height: 1.7; font-variant-numeric: tabular-nums; }
.pm-cleanup-empty { margin: 0; padding: 30px 0; text-align: center; color: var(--pm-muted); }
.pm-cleanup-table-wrap { overflow-x: auto; }
.pm-cleanup-table { width: 100%; min-width: 600px; border-collapse: collapse; font-size: 12px; text-align: left; }
.pm-cleanup-table th, .pm-cleanup-table td { padding: 12px 10px; border-bottom: 1px solid var(--pm-line); vertical-align: top; }
.pm-cleanup-table thead { background: #f7f8fa; color: #4338ca; }
.pm-cleanup-table tbody th { max-width: 180px; overflow-wrap: anywhere; font-weight: 500; }
.pm-cleanup-table td:nth-last-child(-n+2) { white-space: nowrap; text-align: right; font-variant-numeric: tabular-nums; }
.pm-cleanup-table ul, .pm-cleanup-issues ul { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.pm-cleanup-table li { overflow-wrap: anywhere; }
.pm-cleanup-table li span, .pm-cleanup-issues li span { display: block; margin-top: 3px; color: var(--pm-muted); }
.pm-cleanup-issues { margin-top: 16px; padding: 12px; border-radius: 8px; background: #f2eee1; color: #665023; font-size: 12px; overflow-wrap: anywhere; }
.pm-cleanup-issues p { margin: 0 0 10px; line-height: 1.6; }
.pm-cleanup-error { color: #b42318; line-height: 1.7; }
.pm-cleanup-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px; padding: 16px 24px; border-top: 1px solid var(--pm-line); }
.pm-cleanup-actions > button:first-child { margin-right: auto; }
.pm-cleanup-delete { padding: 10px 16px; border-radius: 8px; background: #b42318; color: #fff; }
.pm-cleanup-delete:hover:not(:disabled) { background: #912018; }
.pm-cleanup-content button:disabled { opacity: .45; cursor: not-allowed; }
@media (max-width: 520px) {
  .pm-cleanup-heading, .pm-cleanup-body, .pm-cleanup-actions { padding: 16px; }
  .pm-library-actions { justify-content: flex-start; }
}
.pm-panel { border-radius: 14px; border: 1px solid var(--pm-line); background: var(--pm-surface); box-shadow: 0 6px 22px #17193206; backdrop-filter: none; }
.pm-inner-panels { gap: 16px; }
.pm-inner-panels > .pm-panel { background: var(--pm-surface); border-color: var(--pm-line); }
.pm-list-panel { width: 310px; min-width: 260px; transition: width 240ms cubic-bezier(.16, 1, .3, 1); }
.pm-inner-panels-browse > .pm-list-panel { width: 100%; }
.pm-detail-panel { min-width: 0; }
.pm-list-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 12px 12px 8px; }
.pm-list-controls .pm-search { flex: 1 1 180px; min-width: 0; }
.pm-prompt-sort { flex: 0 1 auto; min-width: 0; max-width: 100%; min-height: 38px; padding: 7px 10px; border: 1px solid var(--pm-line); border-radius: 8px; background: #f7f8fa; color: var(--pm-ink); font-size: 13px; }
.pm-batch-toggle { padding: 6px 8px; border-radius: 8px; color: var(--pm-accent); background: var(--pm-active); font-size: 12px; white-space: nowrap; }
.pm-batch-toolbar { display: flex; flex: 0 0 auto; flex-direction: column; gap: 10px; margin: 0 12px 12px; padding: 12px; border: 1px solid var(--pm-line); border-radius: 9px; background: #f7f7ff; }
.pm-batch-summary { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; color: var(--pm-ink); font-size: 13px; }
.pm-batch-summary label { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
.pm-batch-summary > button { margin-left: auto; padding: 4px 8px; color: var(--pm-accent); }
.pm-batch-hint { margin: 0; color: var(--pm-muted); font-size: 12px; line-height: 1.6; }
.pm-batch-destination { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; color: var(--pm-ink); font-size: 13px; }
.pm-batch-destination .pm-input { flex: 1 1 160px; width: auto; min-width: 0; max-width: 360px; }
.pm-batch-submit { padding: 9px 14px; border-radius: 8px; background: var(--pm-accent); color: #fff; white-space: nowrap; }
.pm-batch-submit:hover:not(:disabled) { background: #4338ca; }
.pm-batch-toolbar button:disabled, .pm-batch-toggle:disabled { opacity: .5; cursor: not-allowed; }
.pm-batch-checkbox, .pm-batch-summary input { width: 18px; height: 18px; flex: 0 0 auto; accent-color: var(--pm-accent); cursor: pointer; }
.pm-batch-checkbox { align-self: center; }
.pm-batch-checkbox:disabled { cursor: not-allowed; }
.pm-card.pm-card-batch-selected { border-color: #8178ed; background: var(--pm-active); }
.pm-batch-error { margin: 0; color: #b42318; font-size: 13px; }
.pm-panel-head, .pm-detail-head { background: transparent; color: var(--pm-ink); border-bottom: 1px solid var(--pm-line); padding: 16px 18px; }
.pm-detail-head .pm-panel-title { color: var(--pm-ink); }
.pm-detail-head .pm-panel-sub, .pm-panel-sub { color: var(--pm-muted); font-size: 12px; opacity: 1; }
.pm-icon-chip { color: var(--pm-accent); background: var(--pm-active); border-radius: 8px; }
.pm-add-btn { color: var(--pm-accent); background: var(--pm-active); }
.pm-add-btn:hover:not(:disabled) { background: #e5e3fc; transform: none; }
.pm-category-grid { grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; }
.pm-cat-all-icon { width: 40px; height: 40px; background: var(--pm-accent); box-shadow: none; font-size: 20px; }
.pm-cat-name { color: var(--pm-ink); }
.pm-count-pill { color: #4338ca; background: var(--pm-active); font-size: 12px; }
.pm-cat-count { color: var(--pm-muted); }
.pm-category-back { color: var(--pm-accent); }
.pm-category-back:hover, .pm-category-bar-actions button:hover { background: var(--pm-active); color: var(--pm-accent); }
.pm-card { border-radius: 9px; background: #fff; border-color: var(--pm-line); }
.pm-card:hover { background: #f7f7ff; border-color: #b8b4f8; box-shadow: none; }
.pm-card-active { background: var(--pm-active); border-color: #b8b4f8; box-shadow: none; }
.pm-search input { border-radius: 8px; background: #f7f8fa; border-color: var(--pm-line); font-size: 14px; }
.pm-search input:focus, .pm-textarea:focus { border-color: #8178ed; box-shadow: 0 0 0 3px #4f46e512; }
.pm-tool-btn { background: #f7f7ff; color: #4338ca; border: 1px solid var(--pm-line); }
.pm-tool-btn:hover { background: #e5e3fc; }
.pm-save-btn, .pm-btn-primary, .pm-gallery-add-btn { background: var(--pm-accent, #4f46e5); color: white; box-shadow: none; }
.pm-save-btn:hover:not(:disabled), .pm-gallery-add-btn:hover { background: #4338ca; color: white; box-shadow: none; }
.pm-textarea { border-radius: 8px; border-color: var(--pm-line); background: #fff; }
.pm-variant-tabs > button { border-radius: 999px; color: var(--pm-muted); border-color: var(--pm-line); background: #fff; font-size: 12px; }
.pm-variant-tabs > button.is-selected { color: #4338ca; background: var(--pm-active); border-color: #b8b4f8; }
.pm-gallery-filters button.is-active, .pm-gallery-select-btn.is-active, .pm-gallery-selection-bar button.pm-gallery-batch-btn { background: #4f46e5; color: white; border-color: #4f46e5; }
.pm-gallery-filters button:hover:not(:disabled), .pm-gallery-select-btn { background: var(--pm-active); color: #4338ca; border-color: #b8b4f8; }
.pm-gallery-card { border-radius: 9px; }
.pm-gallery-card.is-selected { border-color: #4f46e5; box-shadow: 0 0 0 2px #4f46e524; }
.pm-gallery-card.is-selected .pm-gallery-checkbox { background: #4f46e5; }
.pm-workspace :is(button, input, textarea, select):focus-visible { outline: 2px solid #8178ed; outline-offset: 3px; }
.pm-cat-item:focus-within .pm-cat-actions { opacity: 1; }
@media (max-width: 940px) {
  .pm-workspace:has(.pm-root-editor) { height: auto; min-height: 620px; }
  .pm-list-panel { width: 100%; min-width: 0; }
  .pm-inner-panels-browse { flex: 1 1 auto; }
  .pm-inner-panels-browse > .pm-list-panel { height: auto; flex: 1 1 auto; }
  .pm-detail-head { flex-wrap: wrap; gap: 12px; }
}
@media (prefers-reduced-motion: reduce) {
  .pm-list-panel { transition: none; }
}
@media (max-width: 760px) {
  .pm-library-header { flex-wrap: wrap; padding-bottom: 14px; gap: 10px; }
  .pm-category-panel { padding: 12px; gap: 12px; }
  .pm-library-create, .pm-cleanup-trigger { padding-inline: 10px; }
  .pm-library-actions { gap: 6px; }
  .pm-library-heading h1 { font-size: 22px; }
  .pm-category-grid { grid-template-columns: minmax(0, 1fr); }
  .pm-category-grid .pm-cat-item, .pm-cat-create { min-height: 148px; }
}

/* Editor and gallery */
.pm-panel-title { color: var(--pm-ink); }
.pm-storyline-card { border-color: var(--pm-line); background: #f7f7ff; }
.pm-story-toggle { color: var(--pm-accent); background: var(--pm-active); }
.pm-story-toggle:hover:not(:disabled) { color: #fff; background: var(--pm-accent); }
.pm-storyline-mark { background: var(--pm-accent); box-shadow: none; }
.pm-story-add { color: #4338ca; background: var(--pm-active); }
.pm-story-add:hover { color: #fff; background: var(--pm-accent); }
.pm-tree-rail { background: #c7cad8; }
.pm-orphan-label { color: var(--pm-muted); background: #f7f8fa; }
.pm-orphan-label span { color: var(--pm-muted); }
.pm-card-category { color: #4338ca; background: var(--pm-active); }
.pm-card-title { color: var(--pm-ink); }
.pm-card-desc, .pm-card-meta { color: var(--pm-muted); }
.pm-card-thumb { background: #f7f8fa; }
.pm-card-thumb-ph { color: #c7cad8; }
.pm-drag-handle:hover { color: var(--pm-accent); }
.pm-card-drop-before { box-shadow: inset 0 3px var(--pm-accent); }
.pm-card-drop-after { box-shadow: inset 0 -3px var(--pm-accent); }
.pm-card-drop-inside { border-color: #8178ed; background: var(--pm-active); box-shadow: 0 0 0 2px #4f46e524; }
.pm-load-list-btn { color: var(--pm-accent); background: var(--pm-active); }
.pm-load-list-btn:hover { background: #e5e3fc; }
.pm-field-label { color: var(--pm-muted); }
.pm-input { color: var(--pm-ink); background: #fff; border-color: var(--pm-line); border-radius: 8px; }
.pm-input:focus { border-color: #8178ed; box-shadow: 0 0 0 3px #4f46e512; }
.pm-meta-box { background: #f7f8fa; border-color: var(--pm-line); }
.pm-meta-row + .pm-meta-row { border-top-color: var(--pm-line); }
.pm-meta-label { color: var(--pm-muted); }
.pm-meta-value { color: var(--pm-ink); }
.pm-variant-box { border-color: var(--pm-line); background: #f7f8fa; }
.pm-variant-heading strong { color: var(--pm-ink); }
.pm-variant-heading span, .pm-variant-hint { color: var(--pm-muted); }
.pm-variant-heading > button { background: var(--pm-accent); }
.pm-variant-heading > button:hover:not(:disabled) { background: #4338ca; }
.pm-variant-actions button { color: var(--pm-accent); }
.pm-variant-default { color: #4338ca; background: var(--pm-active); }
.pm-image-area { background: #f7f8fa; border-color: var(--pm-line); }
.pm-image-area:hover { border-color: #8178ed; background: #f7f7ff; }
.pm-image-area.pm-drag-over { border-color: var(--pm-accent); background: var(--pm-active); }
.pm-mini-btn { color: var(--pm-muted); background: #f7f8fa; }
.pm-mini-btn:hover { background: #e5e3fc; color: var(--pm-ink); }
.pm-mini-btn.is-active, .pm-mini-btn.is-active:hover { color: #fff; background: #4f46e5; }
.pm-copy-btn:hover { color: var(--pm-accent); background: var(--pm-active); }
.pm-icon-chip-sm.pm-grad-indigo { color: var(--pm-accent); background: var(--pm-active); }
.pm-gallery-header { border-bottom-color: var(--pm-line); }
.pm-gallery-title { color: var(--pm-ink); }
.pm-gallery-sub, .pm-gallery-filters span { color: var(--pm-muted); }
.pm-gallery-filters button { color: var(--pm-muted); background: #f7f8fa; }
.pm-gallery-drop-overlay { border-color: #8178ed; background: #4f46e50f; }
.pm-gallery-drop-hint { color: var(--pm-accent); }
.pm-load-more-btn { color: var(--pm-accent); }
.pm-load-more-btn:hover:not(:disabled) { background: #4f46e514; }
.pm-template-picker > button { color: var(--pm-muted); border-color: var(--pm-line); background: #fff; }
.pm-template-picker > button:hover { border-color: #b8b4f8; background: #f7f7ff; }
.pm-template-picker > button.is-active { color: #4338ca; border-color: #b8b4f8; background: var(--pm-active); box-shadow: 0 0 0 3px #4f46e512; }
.pm-template-picker > button.pm-template-story-active { color: #4338ca; border-color: #8178ed; background: var(--pm-active); }
.pm-template-picker small { color: var(--pm-muted); }
.pm-template-readonly { color: #4338ca; border-color: var(--pm-line); background: #f7f7ff; }
.pm-move-target:hover:not(:disabled), .pm-move-target.is-selected { background: var(--pm-active); color: #4338ca; }
.pm-move-target-mark { color: var(--pm-accent); background: var(--pm-active); }
</style>
