<template>
  <section ref="workspaceEl" class="bm-workspace">
  <div class="bm-root">
    <!-- 左侧：目录树 -->
    <aside class="bm-panel w-72 flex-shrink-0 flex flex-col">
      <div class="bm-panel-head bm-grad-sky">
        <div class="flex items-center gap-2">
          <div class="bm-icon-chip">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
            </svg>
          </div>
          <div>
            <h2 class="bm-panel-title">收藏目录</h2>
            <p class="bm-panel-sub">{{ totalFolders }} 个目录</p>
          </div>
        </div>
        <button @click="openFolderDialog(null)" class="bm-add-btn bm-add-sky" title="添加根目录">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 4v16m8-8H4" />
          </svg>
        </button>
      </div>

      <div class="flex-1 overflow-y-auto bm-scroll p-2.5">
        <div class="bm-smart-views">
          <button v-for="view in smartViews" :key="view.id" class="bm-smart-view"
            :class="{ active: selectedFolderId === view.id }" @click="selectFolder(view.id)">
            <span class="bm-smart-icon">{{ view.icon }}</span>
            <span>{{ view.label }}</span>
            <b>{{ view.count }}</b>
          </button>
        </div>

        <div v-if="folders.length === 0" class="bm-empty">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
          </svg>
          <p>暂无目录</p>
          <span>点击右上角添加</span>
        </div>

        <BookmarkFolderNode
          v-for="folder in rootFolders"
          :key="folder.id"
          :folder="folder"
          :depth="0"
          :selected-id="selectedFolderId"
          :all-folders="folders"
          @select="selectFolder"
          @add-child="openAddChildDialog"
          @rename="openFolderDialog"
          @delete="confirmDeleteFolder"
        />
      </div>

      <!-- 底部工具栏 -->
      <div class="bm-sidebar-footer">
        <button @click="tagManagerVisible = true" class="bm-sidebar-footer-btn">
          <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-4 h-4">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z" />
          </svg>
          <span>标签管理</span>
          <span class="bm-tag-count">{{ tags.length }}</span>
        </button>
      </div>
    </aside>

    <!-- 右侧：链接列表 -->
    <section class="bm-panel flex-1 min-w-0 flex flex-col">
      <div v-if="!selectedFolderId" class="bm-empty h-full">
        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
        </svg>
        <p>请选择一个目录</p>
        <span>选择左侧目录后查看或添加链接</span>
      </div>

      <template v-else>
        <!-- 顶部工具栏 -->
        <div class="bm-detail-head bm-grad-orange">
          <div class="flex items-center gap-2.5 min-w-0">
            <div class="bm-icon-chip">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
              </svg>
            </div>
            <div class="min-w-0">
              <h2 class="bm-panel-title truncate">{{ folderPath(selectedFolderId) }}</h2>
              <p class="bm-panel-sub">{{ currentBookmarks.length }} 个链接</p>
            </div>
          </div>
          <div class="flex items-center gap-2">
            <button @click="openBookmarkDialog(null)" :disabled="isVirtualFolder" class="bm-add-link-btn" :title="isVirtualFolder ? '请先选择具体目录' : '添加链接'">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 4v16m8-8H4" />
              </svg>
              添加链接
            </button>
          </div>
        </div>

        <!-- 搜索 + 标签筛选 -->
        <div class="bm-filters px-5 pt-3 pb-3 flex flex-wrap items-center gap-2">
          <div class="bm-search flex-1">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            <input v-model="searchQuery" type="text" placeholder="搜索标题或链接..." />
          </div>
          <select v-model="filterTag" class="bm-tag-filter">
            <option value="">全部标签</option>
            <option value="无">无</option>
            <option v-for="t in tags" :key="t.id" :value="t.name">{{ t.name }}</option>
          </select>
          <button v-if="selectedFolderId === HISTORY_FOLDER_ID" class="bm-btn-ghost" :disabled="!historyCount" @click="clearHistory">清空浏览记录</button>
          <select v-else v-model="sortMode" class="bm-tag-filter" title="排序方式" aria-label="排序方式">
            <option value="custom">自定义顺序</option>
            <option value="recent">最近更新</option>
            <option value="title">标题排序</option>
          </select>
          <select v-model="gridSize" class="bm-tag-filter" title="视图大小" aria-label="视图大小">
            <option value="compact">小</option>
            <option value="comfortable">中</option>
            <option value="large">大</option>
          </select>
        </div>

        <!-- 瀑布流卡片列表 -->
        <div ref="scrollContainer" @scroll.passive="schedule" class="flex-1 overflow-y-auto bm-scroll px-5 pb-6">
          <div v-if="filteredBookmarks.length === 0" class="bm-empty">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
            </svg>
            <p>{{ searchQuery || filterTag ? '无匹配结果' : selectedFolderId === HISTORY_FOLDER_ID ? '暂无浏览记录' : '暂无链接' }}</p>
            <span>{{ searchQuery || filterTag ? '试试其他筛选条件' : selectedFolderId === HISTORY_FOLDER_ID ? '从快速访问或全部收藏打开的链接会显示在这里。' : '点击右上角添加链接' }}</span>
          </div>

          <div v-else class="bm-masonry">
            <div v-for="(col, ci) in masonryColumns" :key="'c'+ci" class="bm-masonry-col" :style="{ height: layout[ci].height + 'px' }">
              <div v-for="{ bm, origIdx, top } in col" :key="bm.id" v-measure-card="bm.id" class="bm-link-card"
                :style="{ top: top + 'px' }"
                :class="{ 'bm-link-drag-over': dragOverIdx === origIdx }"
                :draggable="canReorder"
                @dragstart="onDragStart(origIdx, $event)"
                @dragend="onDragEnd"
                @dragover.prevent="onDragOver(origIdx)"
                @dragleave="onDragLeave(origIdx)"
                @drop="onDrop(origIdx)">
                <!-- 缩略图区域 -->
                <div v-if="showThumb(bm)" class="bm-card-thumb" :class="'bm-thumb-' + currentThumbType" @click="openLink(bm)">
                  <img v-if="bm.hasImage && imageErrors[bm.id] !== bookmarkThumbnailUrl(bm)" :src="bookmarkThumbnailUrl(bm)" alt="" loading="lazy" decoding="async" @load="delete imageErrors[bm.id]" @error="onImageError(bm, $event)" />
                  <div v-else class="bm-card-thumb-ph">
                    <img v-if="bm.favicon" :src="bm.favicon" alt="" class="bm-card-favicon" @error="onFaviconError(bm, $event)" />
                    <svg v-else xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
                    </svg>
                  </div>
                  <button v-if="bm.hasImage && imageErrors[bm.id] === bookmarkThumbnailUrl(bm)" class="bm-image-retry" @click.stop="retryImage(bm)">图片加载失败 · 点击重试</button>
                  <!-- 上传中遮罩 -->
                  <div v-if="uploadingImage && uploadTargetId === bm.id" class="bm-card-uploading">
                    <svg class="animate-spin h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                      <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                      <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
                    </svg>
                    <span>上传中</span>
                  </div>
                  <!-- 悬浮操作层 -->
                  <div class="bm-card-overlay">
                    <button @click.stop="toggleFavorite(bm)" class="bm-card-action" :class="{ 'bm-favorite-active': bm.favorite }" :title="bm.favorite ? '取消星标' : '添加星标'">
                      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" :fill="bm.favorite ? 'currentColor' : 'none'" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l2.036 6.265a1 1 0 00.95.69h6.588c.969 0 1.371 1.24.588 1.81l-5.33 3.872a1 1 0 00-.364 1.118l2.036 6.265c.3.921-.755 1.688-1.539 1.118l-5.33-3.873a1 1 0 00-1.176 0l-5.33 3.873c-.783.57-1.838-.197-1.539-1.118l2.036-6.265a1 1 0 00-.364-1.118l-5.33-3.873c-.783-.569-.38-1.809.588-1.809h6.588a1 1 0 00.951-.69l2.035-6.265z" />
                      </svg>
                    </button>
                    <button @click.stop="triggerImageUpload(bm)" class="bm-card-action" title="上传缩略图">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                      </svg>
                    </button>
                    <button v-if="bm.hasImage" @click.stop="removeBookmarkImage(bm)" class="bm-card-action bm-danger" title="删除缩略图">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                      </svg>
                    </button>
                    <button @click.stop="copyUrl(bm)" class="bm-card-action" title="复制链接">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                      </svg>
                    </button>
                    <button @click.stop="openBookmarkDialog(bm)" class="bm-card-action" title="编辑">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                      </svg>
                    </button>
                    <button @click.stop="confirmDeleteBookmark(bm)" class="bm-card-action bm-danger" title="删除">
                      <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                      </svg>
                    </button>
                  </div>
                  <!-- 拖拽手柄 -->
                  <div v-if="canReorder" class="bm-drag-handle" title="拖拽排序">
                    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8h16M4 16h16" />
                    </svg>
                  </div>
                </div>
                <!-- 卡片底部信息 -->
                <div class="bm-card-info" @click="openLink(bm)">
                  <div class="bm-card-meta-row">
                    <div class="flex items-center gap-1.5 min-w-0">
                      <button @click.stop="toggleFavorite(bm)" class="bm-inline-favorite" :class="{ active: bm.favorite }" :title="bm.favorite ? '取消星标' : '添加星标'">★</button>
                      <span v-if="bm.tag && bm.tag !== NO_TAG" class="bm-tag-badge">{{ bm.tag }}</span>
                    </div>
                    <span v-if="selectedFolderId === HISTORY_FOLDER_ID" class="bm-card-time">访问于 {{ formatDate(visits[bm.id]) }}</span>
                    <span v-else class="bm-card-time">{{ virtualFolderLabel(bm.folderId) }}{{ formatDateShort(bm.updatedAt || bm.createdAt) }}</span>
                  </div>
                  <h3 class="bm-link-title">{{ bm.title }}</h3>
                  <p v-if="bm.description" class="bm-link-desc">{{ bm.description }}</p>
                  <div v-if="!showThumb(bm)" class="bm-text-tools">
                    <button type="button" @click.stop="triggerImageUpload(bm)">图片</button>
                    <button type="button" @click.stop="copyUrl(bm)">复制</button>
                    <button type="button" @click.stop="openBookmarkDialog(bm)">编辑</button>
                    <button type="button" class="is-danger" @click.stop="confirmDeleteBookmark(bm)">删除</button>
                  </div>
                </div>
              </div>
            </div>
          </div>


        </div>
      </template>
    </section>

    <!-- 目录弹窗 -->
    <div v-if="folderDialog.visible" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center" @click="folderDialog.visible = false">
      <div class="bm-modal" @click.stop>
        <h3 class="bm-modal-title">{{ folderDialog.targetId ? '编辑目录' : '添加目录' }}</h3>
        <label class="bm-field-label">目录名称</label>
        <input v-model="folderDialog.name" ref="folderInput" @keyup.enter="saveFolder" class="bm-input" placeholder="输入目录名称" />
        <label class="bm-field-label mt-3">缩略图类型</label>
        <div class="bm-thumb-type-row">
          <label class="bm-thumb-type-opt" :class="{ active: folderDialog.thumbType === 'portrait' }">
            <input type="radio" value="portrait" v-model="folderDialog.thumbType" class="hidden" />
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5"><rect x="8" y="3" width="8" height="18" rx="1" stroke-width="1.5" /></svg>
            <span>竖屏</span>
          </label>
          <label class="bm-thumb-type-opt" :class="{ active: folderDialog.thumbType === 'landscape' }">
            <input type="radio" value="landscape" v-model="folderDialog.thumbType" class="hidden" />
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5"><rect x="3" y="7" width="18" height="10" rx="1" stroke-width="1.5" /></svg>
            <span>横屏</span>
          </label>
          <label class="bm-thumb-type-opt" :class="{ active: folderDialog.thumbType === 'none' }">
            <input type="radio" value="none" v-model="folderDialog.thumbType" class="hidden" />
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-5 h-5"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728L5.636 5.636m12.728 12.728L18.364 5.636M5.636 18.364l12.728-12.728" /></svg>
            <span>无</span>
          </label>
        </div>
        <div class="bm-modal-actions">
          <button @click="folderDialog.visible = false" class="bm-btn-ghost">取消</button>
          <button @click="saveFolder" class="bm-btn-primary bm-grad-sky-bg">保存</button>
        </div>
      </div>
    </div>

    <!-- 链接弹窗 -->
    <div v-if="bookmarkDialog.visible" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center" @click="bookmarkDialog.visible = false">
      <div class="bm-modal bm-modal-lg" @click.stop>
        <h3 class="bm-modal-title">{{ bookmarkDialog.targetId ? '编辑链接' : '添加链接' }}</h3>
        <div class="space-y-3">
          <div>
            <label class="bm-field-label">标题</label>
            <input v-model="bookmarkDialog.title" ref="bookmarkTitleInput" class="bm-input" placeholder="输入链接标题" />
          </div>
          <div>
            <label class="bm-field-label">链接地址</label>
            <input v-model="bookmarkDialog.url" class="bm-input" placeholder="https://example.com" />
          </div>
          <div>
            <label class="bm-field-label">描述（可选）</label>
            <input v-model="bookmarkDialog.description" class="bm-input" placeholder="输入简短描述" />
          </div>
          <div>
            <label class="bm-field-label">图标地址（可选）</label>
            <input v-model="bookmarkDialog.favicon" class="bm-input" placeholder="https://example.com/favicon.ico" />
          </div>
          <div>
            <label class="bm-field-label">缩略图</label>
            <div class="bm-dropzone"
              :class="{ 'bm-dropzone-active': dragOverDropzone, 'bm-dropzone-filled': pendingImagePreview || (bookmarkDialog.targetId && dialogHasImage) }"
              @dragover.prevent="dragOverDropzone = true"
              @dragleave.prevent="dragOverDropzone = false"
              @drop.prevent="onDropImage"
              @click="triggerDialogImageUpload">
              <img v-if="pendingImagePreview" :src="pendingImagePreview" class="bm-dropzone-preview" />
              <img v-else-if="bookmarkDialog.targetId && dialogHasImage" :src="bookmarkImageUrl(bookmarkDialog.targetId)" class="bm-dropzone-preview" />
              <div v-else class="bm-dropzone-placeholder">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-8 h-8"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>
                <span>拖拽图片到此处</span>
                <span class="bm-dropzone-hint">或点击选择文件</span>
              </div>
              <button v-if="pendingImagePreview || (bookmarkDialog.targetId && dialogHasImage)" @click.stop="clearDialogImage" class="bm-dropzone-clear" title="清除缩略图">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-4 h-4"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
              </button>
              <div v-if="uploadingDialogImage" class="bm-dropzone-loading">
                <svg class="animate-spin h-6 w-6 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
              </div>
            </div>
            <input ref="dialogImageInput" type="file" accept="image/*" class="hidden" @change="onDialogImageSelected" />
          </div>
          <div>
            <label class="bm-field-label">标签</label>
            <select v-model="bookmarkDialog.tag" class="bm-input w-full">
              <option :value="NO_TAG">{{ NO_TAG }}</option>
              <option v-for="t in tags" :key="t.id" :value="t.name">{{ t.name }}</option>
            </select>
            <div class="flex gap-2 mt-2">
              <input v-model="bookmarkNewTag" @keyup.enter="addTagFromBookmark" class="bm-input bm-new-tag-input" placeholder="新增标签" />
              <button @click="addTagFromBookmark" class="bm-btn-primary bm-grad-sky-bg !px-3 !py-2 whitespace-nowrap" title="添加标签">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-4 h-4"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M12 4v16m8-8H4" /></svg>
              </button>
            </div>
          </div>
        </div>
        <div v-if="bookmarkDialog.targetId" class="bm-meta-info">
          <span>创建：{{ formatDate(bookmarks.find(b => b.id === bookmarkDialog.targetId)?.createdAt) }}</span>
          <span>修改：{{ formatDate(bookmarks.find(b => b.id === bookmarkDialog.targetId)?.updatedAt) }}</span>
        </div>
        <div class="bm-modal-actions">
          <button @click="bookmarkDialog.visible = false" class="bm-btn-ghost">取消</button>
          <button @click="saveBookmarkDialog" class="bm-btn-primary bm-grad-orange-bg">保存</button>
        </div>
      </div>
    </div>

    <!-- 标签管理弹窗 -->
    <div v-if="tagManagerVisible" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center" @click="tagManagerVisible = false">
      <div class="bm-modal bm-modal-lg" @click.stop>
        <h3 class="bm-modal-title">标签管理</h3>

        <!-- 新增标签输入 -->
        <div class="bm-tag-add-row">
          <input v-model="newTagName" ref="tagInput" @keyup.enter="addTagQuick" class="bm-input bm-tag-add-input" placeholder="输入标签名称，回车添加" />
          <button @click="addTagQuick" class="bm-btn-primary bm-grad-sky-bg !px-4 !py-2">添加</button>
        </div>

        <!-- 标签列表 -->
        <div class="bm-tag-list">
          <div v-if="tags.length === 0" class="bm-tag-empty">暂无标签</div>
          <div v-for="tag in tags" :key="tag.id" class="bm-tag-row">
            <!-- 编辑态 -->
            <template v-if="editingTagId === tag.id">
              <input v-model="editingTagName" @keyup.enter="saveEditTag" @keyup.esc="cancelEditTag" class="bm-input bm-tag-edit-input" ref="tagEditInput" />
              <div class="flex gap-1.5">
                <button @click="saveEditTag" class="bm-tag-icon-btn bm-save" title="保存">
                  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-4 h-4"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" /></svg>
                </button>
                <button @click="cancelEditTag" class="bm-tag-icon-btn" title="取消">
                  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-4 h-4"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
                </button>
              </div>
            </template>
            <!-- 展示态 -->
            <template v-else>
              <span class="bm-tag-row-name">{{ tag.name }}</span>
              <span class="bm-tag-row-count">{{ tagBookmarkCount(tag.name) }} 个链接</span>
              <div class="flex gap-1.5 ml-auto">
                <button @click="startEditTag(tag)" class="bm-tag-icon-btn" title="编辑">
                  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-3.5 h-3.5"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" /></svg>
                </button>
                <button @click="confirmDeleteTag(tag)" class="bm-tag-icon-btn bm-del" title="删除">
                  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" class="w-3.5 h-3.5"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
                </button>
              </div>
            </template>
          </div>
        </div>

        <div class="bm-modal-actions">
          <button @click="tagManagerVisible = false" class="bm-btn-primary bm-grad-sky-bg">关闭</button>
        </div>
      </div>
    </div>

    <!-- 隐藏的图片上传输入 -->
    <input ref="imageInput" type="file" accept="image/*" class="hidden" @change="onImageSelected" />
  </div>
  </section>
</template>

<script setup>
import { ref, computed, reactive, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useBookmarkWindow } from '../composables/useBookmarkWindow.js'
import BookmarkFolderNode from './BookmarkFolderNode.vue'
import { applyRouteQuery } from '../composables/useRouteSearch.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'
import { MEDIA_API_BASE } from '../api/client.js'
import { useLinks } from '../composables/useLinks.js'
import { newLinkId as genId } from '../utils/quickLinks.js'
import { alertDialog, confirmDialog } from '../composables/appDialog.js'

const linksStore = useLinks()

const workspaceEl = ref(null)
useVisualHeight(workspaceEl)

// ========== 数据结构 ==========
// 文件夹：{ id, name, parentId, createdAt }
// 书签：{ id, folderId, title, url, description, favicon, hasImage, tag, createdAt, updatedAt }
// 标签：{ id, name }

const API_BASE = MEDIA_API_BASE
const visits = linksStore.visits
const HISTORY_FOLDER_ID = '__history__'
const STORAGE_KEY_GRID_SIZE = 'bm-grid-size'
const GRID_SIZES = ['compact', 'comfortable', 'large']
const ALL_FOLDER_ID = '__all__'
const FAVORITES_FOLDER_ID = '__favorites__'
const RECENT_FOLDER_ID = '__recent__'
const NO_TAG = '无'

// ========== 目录数据 ==========
const folders = linksStore.folders
const selectedFolderId = ref(null)

// ========== 书签数据 ==========
const bookmarks = linksStore.bookmarks
const searchQuery = ref('')
applyRouteQuery(searchQuery)
const filterTag = ref('')
const sortMode = ref('custom')
let storedGridSize
try { storedGridSize = localStorage.getItem(STORAGE_KEY_GRID_SIZE) } catch { /* Optional preference. */ }
const gridSize = ref(GRID_SIZES.includes(storedGridSize) ? storedGridSize : 'comfortable')
watch(gridSize, (value) => {
  try { localStorage.setItem(STORAGE_KEY_GRID_SIZE, value) } catch { /* Keep the in-memory size. */ }
})
const imageErrors = ref({})

// ========== 标签数据 ==========
const tags = linksStore.tags
const tagManagerVisible = ref(false)
const newTagName = ref('')
const tagInput = ref(null)
const editingTagId = ref(null)
const editingTagName = ref('')
const tagEditInput = ref(null)

// 链接弹窗中快速新增标签
const bookmarkNewTag = ref('')

// ========== 弹窗状态 ==========
const folderDialog = reactive({ visible: false, targetId: null, parentId: null, name: '', thumbType: 'portrait' })
const bookmarkDialog = reactive({ visible: false, targetId: null, title: '', url: '', description: '', favicon: '', tag: NO_TAG })
const folderInput = ref(null)
const bookmarkTitleInput = ref(null)
const imageInput = ref(null)
const dialogImageInput = ref(null)
const uploadingImage = ref(false)

// 弹窗拖拽图片
const dragOverDropzone = ref(false)
const pendingImage = ref(null)         // 待上传的 File
const pendingImagePreview = ref('')    // base64 预览
const uploadingDialogImage = ref(false)
const dialogImageRemoved = ref(false)  // 编辑时标记是否清除了已有图片

// ========== 计算属性 ==========
const totalFolders = computed(() => folders.value.length)
const favoriteCount = computed(() => bookmarks.value.filter(bookmark => bookmark.favorite).length)
const virtualIds = [ALL_FOLDER_ID, FAVORITES_FOLDER_ID, RECENT_FOLDER_ID, HISTORY_FOLDER_ID]
const isVirtualFolder = computed(() => virtualIds.includes(selectedFolderId.value))
watch(folders, rows => {
  if (selectedFolderId.value && !isVirtualFolder.value && !rows.some(row => row.id === selectedFolderId.value)) {
    selectedFolderId.value = ALL_FOLDER_ID
    sortMode.value = 'recent'
  }
})
const historyCount = computed(() => bookmarks.value.filter(b => visits.value[b.id]).length)
const smartViews = computed(() => [
  { id: ALL_FOLDER_ID, label: '全部链接', icon: '⌘', count: bookmarks.value.length },
  { id: FAVORITES_FOLDER_ID, label: '常用链接', icon: '★', count: favoriteCount.value },
  { id: HISTORY_FOLDER_ID, label: '最近浏览', icon: '◷', count: historyCount.value },
  { id: RECENT_FOLDER_ID, label: '最近更新', icon: '↗', count: bookmarks.value.filter(bookmark => Date.now() - new Date(bookmark.updatedAt || bookmark.createdAt || 0).getTime() < 1000 * 60 * 60 * 24 * 30).length },
])

const rootFolders = computed(() => folders.value.filter(f => !f.parentId))

const currentBookmarks = computed(() => {
  if (!selectedFolderId.value) return []
  if (selectedFolderId.value === ALL_FOLDER_ID) return bookmarks.value
  if (selectedFolderId.value === FAVORITES_FOLDER_ID) return bookmarks.value.filter(bookmark => bookmark.favorite)
  if (selectedFolderId.value === HISTORY_FOLDER_ID) return bookmarks.value.filter(b => visits.value[b.id])
  if (selectedFolderId.value === RECENT_FOLDER_ID) {
    return bookmarks.value.filter(bookmark => Date.now() - new Date(bookmark.updatedAt || bookmark.createdAt || 0).getTime() < 1000 * 60 * 60 * 24 * 30)
  }
  return bookmarks.value.filter(b => b.folderId === selectedFolderId.value)
})

// 当前目录的缩略图类型
const currentThumbType = computed(() => {
  const folder = folders.value.find(f => f.id === selectedFolderId.value)
  return folder?.thumbType || (isVirtualFolder.value ? 'landscape' : 'portrait')
})
const showThumb = (bm) => currentThumbType.value !== 'none' && Boolean(bm.hasImage || (uploadingImage.value && uploadTargetId.value === bm.id))

const filteredBookmarks = computed(() => {
  let result = currentBookmarks.value
  if (filterTag.value) {
    result = result.filter(b => (b.tag || '无') === filterTag.value)
  }
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    result = result.filter(b =>
      b.title.toLowerCase().includes(q) ||
      b.url.toLowerCase().includes(q) ||
      (b.description || '').toLowerCase().includes(q)
    )
  }
  if (selectedFolderId.value === HISTORY_FOLDER_ID) {
    return [...result].sort((a, b) => visits.value[b.id].localeCompare(visits.value[a.id]))
  }
  if (sortMode.value === 'recent' || selectedFolderId.value === RECENT_FOLDER_ID) {
    return [...result].sort((a, b) => new Date(b.updatedAt || b.createdAt || 0) - new Date(a.updatedAt || a.createdAt || 0))
  }
  if (sortMode.value === 'title') {
    return [...result].sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'))
  }
  return result
})

const canReorder = computed(() => !isVirtualFolder.value && sortMode.value === 'custom' && !searchQuery.value && !filterTag.value)

// Only keep the viewport and a surrounding buffer mounted.
const { scrollContainer, masonryColumns, layout, schedule, resetPagination, vMeasureCard, pinnedIndex } =
  useBookmarkWindow(filteredBookmarks, currentThumbType, gridSize)
watch([selectedFolderId, searchQuery, filterTag, sortMode], resetPagination)

// 构建目录路径（面包屑）
const folderPath = (id) => {
  if (id === ALL_FOLDER_ID) return '全部链接'
  if (id === FAVORITES_FOLDER_ID) return '常用链接'
  if (id === HISTORY_FOLDER_ID) return '最近浏览'
  if (id === RECENT_FOLDER_ID) return '最近 30 天'
  const parts = []
  let current = folders.value.find(f => f.id === id)
  while (current) {
    parts.unshift(current.name)
    current = folders.value.find(f => f.id === current.parentId)
  }
  return parts.join(' / ')
}

const virtualFolderLabel = (folderId) => {
  if (!isVirtualFolder.value) return ''
  const folder = folders.value.find(item => item.id === folderId)
  return folder ? `${folder.name} · ` : ''
}

// ========== 目录操作 ==========
const openFolderDialog = (id) => {
  if (id) {
    const folder = folders.value.find(f => f.id === id)
    folderDialog.targetId = id
    folderDialog.name = folder?.name || ''
    folderDialog.parentId = folder?.parentId || null
    folderDialog.thumbType = folder?.thumbType || 'portrait'
  } else {
    folderDialog.targetId = null
    folderDialog.name = ''
    folderDialog.parentId = null
    folderDialog.thumbType = 'portrait'
  }
  folderDialog.visible = true
  nextTick(() => folderInput.value?.focus())
}

// 添加子目录：targetId 为空，parentId 为父目录 id
const openAddChildDialog = (parentId) => {
  folderDialog.targetId = null
  folderDialog.name = ''
  folderDialog.parentId = parentId
  folderDialog.thumbType = 'portrait'
  folderDialog.visible = true
  nextTick(() => folderInput.value?.focus())
}

const saveFolder = () => {
  const name = folderDialog.name.trim()
  if (!name) return

  if (folderDialog.targetId) {
    const idx = folders.value.findIndex(f => f.id === folderDialog.targetId)
    if (idx >= 0) {
      folders.value[idx].name = name
      folders.value[idx].thumbType = folderDialog.thumbType
    }
  } else {
    folders.value.push({
      id: genId(),
      name,
      parentId: folderDialog.parentId,
      thumbType: folderDialog.thumbType,
      createdAt: new Date().toISOString(),
    })
  }
  folderDialog.visible = false
}

const confirmDeleteFolder = async (id) => {
  const folder = folders.value.find(f => f.id === id)
  if (!folder) return
  // 统计该目录及其子目录下的所有链接
  const descendantIds = getDescendantIds(id)
  const count = bookmarks.value.filter(b => descendantIds.includes(b.folderId)).length
  const childCount = folders.value.filter(f => f.parentId === id).length
  let message = `确定删除目录「${folder.name}」吗？`
  if (childCount > 0) message += `\n该目录下有 ${childCount} 个子目录也会被删除。`
  if (count > 0) message += `\n共 ${count} 个链接也会被删除。`
  const accepted = await confirmDialog({
    title: '删除目录',
    message,
    confirmText: '删除',
    tone: 'danger',
  })
  if (!accepted) return
  deleteFolder(id)
}

const getDescendantIds = (id) => {
  const ids = [id]
  const children = folders.value.filter(f => f.parentId === id)
  for (const child of children) {
    ids.push(...getDescendantIds(child.id))
  }
  return ids
}

const deleteFolder = (id) => {
  const ids = getDescendantIds(id)
  folders.value = folders.value.filter(f => !ids.includes(f.id))
  bookmarks.value = bookmarks.value.filter(b => !ids.includes(b.folderId))
  if (ids.includes(selectedFolderId.value)) {
    selectedFolderId.value = ALL_FOLDER_ID
  }
}

const selectFolder = (id) => {
  selectedFolderId.value = id
  linksStore.setLastView(id)
  sortMode.value = isVirtualFolder.value ? 'recent' : 'custom'
  searchQuery.value = ''
  filterTag.value = ''
}

// ========== 书签操作 ==========
const openBookmarkDialog = (bm) => {
  if (!bm && isVirtualFolder.value) return
  if (bm) {
    bookmarkDialog.targetId = bm.id
    bookmarkDialog.title = bm.title
    bookmarkDialog.url = bm.url
    bookmarkDialog.description = bm.description || ''
    bookmarkDialog.favicon = bm.favicon || ''
    bookmarkDialog.tag = bm.tag || NO_TAG
  } else {
    bookmarkDialog.targetId = null
    bookmarkDialog.title = ''
    bookmarkDialog.url = ''
    bookmarkDialog.description = ''
    bookmarkDialog.favicon = ''
    bookmarkDialog.tag = NO_TAG
  }
  // 重置拖拽图片状态
  releasePendingImagePreview()
  pendingImage.value = null
  dialogImageRemoved.value = false
  bookmarkDialog.visible = true
  bookmarkNewTag.value = ''
  nextTick(() => bookmarkTitleInput.value?.focus())
}

// 弹窗中是否有图片（已有或待上传）
const dialogHasImage = computed(() => {
  if (!bookmarkDialog.targetId) return false
  const bm = bookmarks.value.find(b => b.id === bookmarkDialog.targetId)
  return bm ? bm.hasImage : false
})

const saveBookmarkDialog = async () => {
  const title = bookmarkDialog.title.trim()
  const url = bookmarkDialog.url.trim()
  if (!title || !url) return
  const now = new Date().toISOString()
  let newBookmarkId = null

  if (bookmarkDialog.targetId) {
    const idx = bookmarks.value.findIndex(b => b.id === bookmarkDialog.targetId)
    if (idx >= 0) {
      bookmarks.value[idx] = {
        ...bookmarks.value[idx],
        title,
        url,
        description: bookmarkDialog.description,
        favicon: bookmarkDialog.favicon,
        tag: bookmarkDialog.tag,
        updatedAt: now,
      }
      newBookmarkId = bookmarkDialog.targetId
    }
  } else {
    // 新增链接插入最前面
    newBookmarkId = genId()
    bookmarks.value.unshift({
      id: newBookmarkId,
      folderId: selectedFolderId.value,
      title,
      url,
      description: bookmarkDialog.description,
      favicon: bookmarkDialog.favicon,
      hasImage: false,
      tag: bookmarkDialog.tag,
      favorite: false,
      createdAt: now,
      updatedAt: now,
    })
  }

  // 处理缩略图
  if (pendingImage.value && newBookmarkId) {
    await uploadBookmarkImage(newBookmarkId, pendingImage.value)
  } else if (dialogImageRemoved.value && newBookmarkId) {
    // 编辑时清除了已有图片
    const bm = bookmarks.value.find(b => b.id === newBookmarkId)
    if (bm) {
      try {
        await fetch(`${API_BASE}/api/bookmarks/${newBookmarkId}/image`, { method: 'DELETE' })
        bm.hasImage = false
        delete bm.imageVersion
        delete imageErrors.value[newBookmarkId]
      } catch (e) { /* ignore */ }
    }
  }

  bookmarkDialog.visible = false
  releasePendingImagePreview()
  pendingImage.value = null
}

const confirmDeleteBookmark = async (bm) => {
  const accepted = await confirmDialog({
    title: '删除链接',
    message: `确定删除链接「${bm.title}」吗？`,
    confirmText: '删除',
    tone: 'danger',
  })
  if (!accepted) return
  bookmarks.value = bookmarks.value.filter(b => b.id !== bm.id)
}

const toggleFavorite = (bookmark) => {
  bookmark.favorite = !bookmark.favorite
  bookmark.updatedAt = new Date().toISOString()
  linksStore.flush().catch(() => {})
}

// ========== 时间格式化 ==========
const formatDate = (iso) => {
  if (!iso) return '-'
  const d = new Date(iso)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const formatDateShort = (iso) => {
  if (!iso) return ''
  const d = new Date(iso)
  const pad = (n) => String(n).padStart(2, '0')
  const now = new Date()
  if (d.getFullYear() === now.getFullYear()) {
    return `${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
  }
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

// ========== 标签操作 ==========
// 标签管理弹窗：快速添加
const addTagQuick = async () => {
  const name = newTagName.value.trim()
  if (!name) return
  if (tags.value.some(t => t.name === name)) {
    await alertDialog({ title: '标签已存在', message: '标签名称已存在' })
    return
  }
  tags.value.push({ id: genId(), name })
  newTagName.value = ''
  nextTick(() => tagInput.value?.focus())
}

// 行内编辑
const startEditTag = (tag) => {
  editingTagId.value = tag.id
  editingTagName.value = tag.name
  nextTick(() => tagEditInput.value?.focus())
}
const saveEditTag = async () => {
  const name = editingTagName.value.trim()
  if (!name) { cancelEditTag(); return }
  const tag = tags.value.find(t => t.id === editingTagId.value)
  if (!tag) { cancelEditTag(); return }
  if (name === tag.name) { cancelEditTag(); return }
  if (tags.value.some(t => t.name === name && t.id !== tag.id)) {
    await alertDialog({ title: '标签已存在', message: '标签名称已存在' })
    return
  }
  const oldName = tag.name
  tag.name = name
  bookmarks.value.forEach(b => { if (b.tag === oldName) b.tag = name })
  cancelEditTag()
}
const cancelEditTag = () => {
  editingTagId.value = null
  editingTagName.value = ''
}

// 删除标签
const confirmDeleteTag = async (tag) => {
  const accepted = await confirmDialog({
    title: '删除标签',
    message: `确定删除标签「${tag.name}」吗？\n使用该标签的链接将变为"${NO_TAG}"。`,
    confirmText: '删除',
    tone: 'danger',
  })
  if (!accepted) return
  bookmarks.value.forEach(b => { if (b.tag === tag.name) b.tag = NO_TAG })
  tags.value = tags.value.filter(t => t.id !== tag.id)
}

// 统计某标签下的链接数
const tagBookmarkCount = (tagName) => bookmarks.value.filter(b => b.tag === tagName).length

// 链接弹窗中快速新增标签
const addTagFromBookmark = () => {
  const name = bookmarkNewTag.value.trim()
  if (!name) return
  if (tags.value.some(t => t.name === name)) {
    bookmarkDialog.tag = name
    bookmarkNewTag.value = ''
    return
  }
  tags.value.push({ id: genId(), name })
  bookmarkDialog.tag = name
  bookmarkNewTag.value = ''
}

const openLink = (bm) => {
  window.open(bm.url, '_blank', 'noopener')
  linksStore.visit(bm.id)
}

async function clearHistory() {
  if (await confirmDialog({ title: '清空浏览记录', message: '所有设备的链接浏览记录都会清空。收藏、星标和目录会保留。', confirmText: '清空记录', cancelText: '取消', tone: 'danger' })) {
    await linksStore.clearHistory()
  }
}

const copyUrl = async (bm) => {
  try {
    await navigator.clipboard.writeText(bm.url)
    await alertDialog({ title: '已复制', message: '链接已复制到剪贴板' })
  } catch {
    await alertDialog({ title: '复制失败', message: '复制失败，请手动复制' })
  }
}

const onFaviconError = (bm, ev) => {
  ev.target.style.display = 'none'
}

const onImageError = (bm) => {
  imageErrors.value[bm.id] = bookmarkThumbnailUrl(bm)
}

const retryImage = (bm) => {
  delete imageErrors.value[bm.id]
}

// ========== 图片操作 ==========
const bookmarkImageUrl = (id) => `${API_BASE}/api/bookmarks/${encodeURIComponent(id)}/image`
const bookmarkThumbnailUrl = (bm) => {
  return `${API_BASE}/api/bookmarks/${encodeURIComponent(bm.id)}/thumbnail?v=${encodeURIComponent(bm?.imageVersion || '')}`
}

// 弹窗拖拽图片处理
const onDropImage = async (e) => {
  dragOverDropzone.value = false
  const file = e.dataTransfer?.files?.[0]
  if (file && file.type.startsWith('image/')) {
    setPendingImage(file)
  } else {
    await alertDialog({ title: '无法添加', message: '请拖入图片文件' })
  }
}

const triggerDialogImageUpload = () => {
  if (pendingImagePreview.value || (bookmarkDialog.targetId && dialogHasImage.value)) return
  dialogImageInput.value?.click()
}

const onDialogImageSelected = (e) => {
  const file = e.target.files?.[0]
  if (file) setPendingImage(file)
  e.target.value = ''
}

const setPendingImage = (file) => {
  releasePendingImagePreview()
  pendingImage.value = file
  pendingImagePreview.value = URL.createObjectURL(file)
  dialogImageRemoved.value = false
}

const releasePendingImagePreview = () => {
  if (pendingImagePreview.value?.startsWith('blob:')) URL.revokeObjectURL(pendingImagePreview.value)
  pendingImagePreview.value = ''
}

watch(() => bookmarkDialog.visible, (visible) => {
  if (!visible) {
    releasePendingImagePreview()
    pendingImage.value = null
  }
})

const clearDialogImage = () => {
  pendingImage.value = null
  releasePendingImagePreview()
  // 如果编辑的是已有图片的书签，标记为需要删除
  if (bookmarkDialog.targetId && dialogHasImage.value) {
    dialogImageRemoved.value = true
  }
}

const triggerImageUpload = (bm) => {
  // 记住当前要上传的目标书签
  uploadTargetId.value = bm.id
  imageInput.value?.click()
}

const onImageSelected = async (e) => {
  const file = e.target.files?.[0]
  if (!file || !uploadTargetId.value) return
  e.target.value = ''
  await uploadBookmarkImage(uploadTargetId.value, file)
  uploadTargetId.value = null
}

const uploadBookmarkImage = async (bookmarkId, file) => {
  uploadingImage.value = true
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await fetch(`${API_BASE}/api/bookmarks/${bookmarkId}/image`, {
      method: 'POST',
      body: formData,
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '上传失败')
    const idx = bookmarks.value.findIndex(b => b.id === bookmarkId)
    if (idx >= 0) bookmarks.value[idx].hasImage = true
    if (idx >= 0) bookmarks.value[idx].imageVersion = data.imageVersion
    delete imageErrors.value[bookmarkId]
  } catch (e) {
    await alertDialog({ title: '上传失败', message: e.message })
  } finally {
    uploadingImage.value = false
  }
}

const removeBookmarkImage = async (bm) => {
  const accepted = await confirmDialog({
    title: '删除缩略图',
    message: '确定删除缩略图吗？',
    confirmText: '删除',
    tone: 'danger',
  })
  if (!accepted) return
  try {
    const res = await fetch(`${API_BASE}/api/bookmarks/${bm.id}/image`, { method: 'DELETE' })
    if (!res.ok) {
      const data = await res.json()
      throw new Error(data.detail || '删除失败')
    }
    bm.hasImage = false
    delete bm.imageVersion
    delete imageErrors.value[bm.id]
  } catch (e) {
    await alertDialog({ title: '删除失败', message: e.message })
  }
}

const uploadTargetId = ref(null)

// ========== 拖拽排序 ==========
const dragSrcIdx = ref(null)
const dragOverIdx = ref(null)

const onDragStart = (idx, ev) => {
  if (!canReorder.value) return
  dragSrcIdx.value = idx
  pinnedIndex.value = idx
  ev.dataTransfer.effectAllowed = 'move'
  // 设置拖拽时的半透明效果
  ev.target.style.opacity = '0.5'
  // 延迟重置，避免拖拽图片也变透明
  requestAnimationFrame(() => { ev.target.style.opacity = '' })
}

const onDragOver = (idx) => {
  dragOverIdx.value = idx
}

const onDragLeave = (idx) => {
  if (dragOverIdx.value === idx) dragOverIdx.value = null
}

const onDragEnd = () => {
  dragSrcIdx.value = null
  dragOverIdx.value = null
  pinnedIndex.value = null
}

const onDrop = (dropIdx) => {
  if (!canReorder.value) return
  dragOverIdx.value = null
  const srcIdx = dragSrcIdx.value
  onDragEnd()
  if (srcIdx === null || srcIdx === dropIdx) return

  // 在 filteredBookmarks 视图中完成排序后，同步到 bookmarks 源数组
  const list = [...filteredBookmarks.value]
  const [moved] = list.splice(srcIdx, 1)
  list.splice(dropIdx, 0, moved)

  // 根据 list 顺序重新排列 bookmarks 数组中该 folderId 下的项
  const folderId = selectedFolderId.value
  const otherBookmarks = bookmarks.value.filter(b => b.folderId !== folderId)
  const reordered = list.map(b => ({ ...b }))
  bookmarks.value = [...otherBookmarks, ...reordered]

  dragSrcIdx.value = null
}

// ========== 初始化 ==========
onMounted(async () => {
  const savedView = await linksStore.load()
  selectedFolderId.value = virtualIds.includes(savedView) || folders.value.some(folder => folder.id === savedView)
    ? savedView
    : ALL_FOLDER_ID
  sortMode.value = isVirtualFolder.value ? 'recent' : 'custom'
  nextTick(schedule)
})

onUnmounted(() => {
  releasePendingImagePreview()
  pendingImage.value = null
})
</script>

<style scoped>
/* 容器 */
.bm-workspace {
  --ink: #233d2e;
  --muted: #777b70;
  --line: #e3e2d9;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  color: var(--ink);
}

.bm-root {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
}

.bm-root > aside { width: 240px; background: transparent; border-right: 1px solid var(--line); }
.bm-root > aside, .bm-root > section { min-height: 0; }
.bm-root > section { background: transparent; }
.bm-workspace :is(button, a, input, select, textarea):focus-visible { outline: 2px solid #3d6a4c; outline-offset: 2px; }

/* 面板通用 */
.bm-panel {
  background: transparent;
  border: 0;
  border-radius: 0;
  box-shadow: none;
  overflow: hidden;
}

.bm-panel-head {
  padding: 20px 16px 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--ink);
}
.bm-panel-title { font-size: 14px; font-weight: 650; line-height: 1.3; color: #414c3c; }
.bm-panel-sub { font-size: 12px; color: var(--muted); margin-top: 3px; opacity: 1; }
.bm-detail-head .bm-panel-title { font-family: 'Noto Serif SC', 'Source Han Serif SC', 'Songti SC', 'SimSun', serif; font-size: 28px; font-weight: 600; letter-spacing: .03em; color: var(--ink); }

/* 渐变头改为纸色 */
.bm-grad-sky, .bm-grad-orange { background: transparent; }
.bm-grad-sky-bg, .bm-grad-orange-bg { background: #34563e; }

.bm-panel-head .bm-icon-chip, .bm-detail-head .bm-icon-chip { display: none; }
.bm-icon-chip svg { width: 18px; height: 18px; }

/* 添加按钮 */
.bm-add-btn {
  width: 28px; height: 28px;
  border-radius: 6px;
  display: flex; align-items: center; justify-content: center;
  background: transparent;
  color: #515c4b;
  flex-shrink: 0;
}
.bm-add-btn:hover { background: #e3e6dc; transform: none; }
.bm-add-btn svg { width: 16px; height: 16px; }

/* 添加链接按钮 */
.bm-add-link-btn {
  display: flex; align-items: center; gap: 6px;
  height: 36px;
  padding: 0 14px;
  font-size: 14px; font-weight: 500;
  color: #fff;
  background: #34563e;
  border: 1px solid #34563e;
  border-radius: 7px;
}
.bm-add-link-btn:hover { background: #264431; transform: none; }
.bm-add-link-btn:disabled { opacity: .42; cursor: not-allowed; transform: none; }
.bm-add-link-btn svg { width: 14px; height: 14px; }

.bm-smart-views { display: grid; gap: 3px; padding-bottom: 8px; margin-bottom: 8px; }
.bm-smart-view { display: grid; grid-template-columns: 22px 1fr auto; align-items: center; gap: 8px; width: 100%; min-height: 40px; padding: 8px 10px; color: #414c3c; border: 1px solid transparent; border-radius: 6px; text-align: left; }
.bm-smart-view:hover { background: #fffefb; }
.bm-smart-view.active { color: #414c3c; border-color: transparent; background: #fffefb; box-shadow: inset 0 0 0 2px #456748; }
.bm-smart-view b { min-width: 20px; color: #747b6d; background: transparent; font-size: 12px; font-weight: 500; text-align: right; }
.bm-smart-icon { display: grid; place-items: center; width: 22px; height: 22px; color: #747b6d; background: transparent; font-size: 13px; font-weight: 600; }

/* 空状态 */
.bm-empty {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 48px 16px; text-align: center; color: #7c8374;
}
.bm-empty svg { width: 40px; height: 40px; margin-bottom: 12px; opacity: 0.5; }
.bm-empty p { font-size: 15px; font-weight: 550; color: #506148; }
.bm-empty span { font-size: 13px; margin-top: 6px; color: #7c8374; }

/* 搜索框 */
.bm-search {
  position: relative;
  display: flex; align-items: center;
}
.bm-search svg { position: absolute; left: 11px; width: 15px; height: 15px; color: #787e72; pointer-events: none; }
.bm-search input {
  width: 100%;
  height: 38px;
  padding: 8px 12px 8px 33px;
  font-size: 14px;
  color: #233d2e;
  background: #fff;
  border: 1px solid #d6d7ce;
  border-radius: 8px;
  outline: none;
}
.bm-search input:focus {
  background: #fffefb;
  border-color: #3d6a4c;
  box-shadow: 0 0 0 3px #34563e14;
}

/* 标签筛选下拉 */
.bm-tag-filter {
  flex-shrink: 0;
  height: 38px;
  padding: 0 12px;
  font-size: 13px;
  color: #515c4b;
  background: #fff;
  border: 1px solid #d6d7ce;
  border-radius: 8px;
  outline: none;
  cursor: pointer;
}
.bm-tag-filter:hover { border-color: #a7b89c; }
.bm-tag-filter:focus {
  background: #fffefb;
  border-color: #3d6a4c;
  box-shadow: 0 0 0 3px #34563e14;
}

/* 瀑布流容器 */
.bm-masonry {
  overflow-anchor: none;
  display: flex;
  gap: 8px;
}
.bm-masonry-col {
  position: relative;
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* 链接卡片 */
.bm-link-card {
  position: absolute;
  left: 0;
  right: 0;
  margin-bottom: 0;
  border-radius: 8px;
  border: 1px solid #e3e2d9;
  background: #fffefb;
  overflow: hidden;
  cursor: grab;
  display: flex;
  flex-direction: column;
}
.bm-image-retry { position: absolute; inset: 0; width: 100%; background: #f3f4f0; color: #65735c; font-size: 12px; cursor: pointer; }
.bm-link-card:hover { border-color: #a7b89c; }
.bm-favorite-active { color: #b8860b !important; }
.bm-inline-favorite { flex-shrink: 0; color: #c5c9bc; font-size: 14px; line-height: 1; }
.bm-inline-favorite:hover, .bm-inline-favorite.active { color: #b8860b; }
.bm-link-card:active { cursor: grabbing; }
.bm-link-drag-over {
  border-color: #456748 !important;
  background: #f4f7f1 !important;
  box-shadow: inset 0 0 0 2px #456748;
}

/* 缩略图区域 */
.bm-card-thumb {
  flex-shrink: 0;
  position: relative;
  width: 100%;
  background: #e7e7de;
  overflow: hidden;
  cursor: pointer;
}
.bm-thumb-portrait { aspect-ratio: 3 / 4; }
.bm-thumb-landscape { aspect-ratio: 16 / 9; }
.bm-card-thumb img {
  width: 100%; height: 100%; object-fit: cover;
  display: block;
}

/* 缩略图占位 */
.bm-card-thumb-ph {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  color: #cbd5e1;
}
.bm-card-thumb-ph svg { width: 32px; height: 32px; opacity: 0.5; }
.bm-card-favicon { width: 28px; height: 28px; border-radius: 6px; object-fit: contain; }

@media (max-width: 900px) {
  .bm-root { flex-direction: column; overflow: auto; }
  .bm-smart-views { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .bm-smart-view { gap: 4px; min-height: 36px; padding: 5px 7px; }
  .bm-root > aside { width: 100%; max-height: 220px; border-right: 0; border-bottom: 1px solid var(--line); }
  .bm-detail-head .bm-panel-title { font-size: 22px; }
  .bm-filters .bm-search { flex: 1 1 100%; }
  .bm-tag-filter { flex: 1 1 0; min-width: 0; }
}

/* 上传中遮罩 */
.bm-card-uploading {
  position: absolute; inset: 0;
  background: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(4px);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 6px; color: #fff; font-size: 12px; font-weight: 500;
}

/* 悬浮操作层 */
.bm-card-overlay {
  position: absolute; inset: 0;
  background: linear-gradient(to top, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0.1) 60%, transparent 100%);
  display: flex; align-items: flex-end; justify-content: flex-end;
  gap: 5px; padding: 8px;
  opacity: 0; transition: opacity 0.2s;
}
.bm-link-card:hover .bm-card-overlay { opacity: 1; }

.bm-card-action {
  width: 28px; height: 28px;
  background: rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(8px);
  border-radius: 7px;
  display: flex; align-items: center; justify-content: center;
  color: #fff; transition: all 0.15s;
}
.bm-card-action:hover { background: rgba(255, 255, 255, 0.35); }
.bm-card-action.bm-danger:hover { background: rgba(244, 63, 94, 0.6); }
.bm-card-action svg { width: 14px; height: 14px; }

/* 拖拽手柄 */
.bm-drag-handle {
  position: absolute; top: 6px; left: 6px;
  width: 22px; height: 22px;
  background: rgba(0, 0, 0, 0.35);
  backdrop-filter: blur(6px);
  border-radius: 6px;
  display: flex; align-items: center; justify-content: center;
  color: rgba(255,255,255,0.7);
  cursor: grab;
  transition: all 0.15s;
  opacity: 0;
}
.bm-drag-handle svg { width: 12px; height: 12px; }
.bm-link-card:hover .bm-drag-handle { opacity: 1; }
.bm-drag-handle:hover { background: rgba(0, 0, 0, 0.55); color: #fff; }
.bm-link-card:active .bm-drag-handle { cursor: grabbing; }

/* 卡片底部信息 */
.bm-card-info {
  padding: 8px 10px 10px;
  cursor: pointer;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 44px;
}
.bm-link-title {
  font-size: 13px; font-weight: 600; color: #414c3c;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.bm-link-desc {
  font-size: 12px; color: #747b6d; margin-top: 2px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.bm-text-tools {
  position: absolute; right: 6px; bottom: 6px; z-index: 2;
  display: flex; gap: 2px; padding: 2px;
  border-radius: 6px; background: #fffefbeb;
  opacity: 0;
}
.bm-link-card:hover .bm-text-tools, .bm-link-card:focus-within .bm-text-tools { opacity: 1; }
.bm-text-tools button { padding: 3px 6px; border-radius: 4px; color: #34563e; font-size: 12px; }
.bm-text-tools button:hover { background: #e7eee4; }
.bm-text-tools .is-danger { color: #a54435; }
@media (hover: none) { .bm-text-tools { opacity: 1; } }

.bm-card-meta-row {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 2px;
}
.bm-tag-badge {
  display: inline-block;
  padding: 1px 6px;
  font-size: 11px; font-weight: 550; line-height: 1.45;
  color: #34563e;
  background: #e7eee4;
  border-radius: 4px;
  white-space: nowrap;
}
.bm-card-time {
  font-size: 11px; color: #8a9084;
  white-space: nowrap;
}

/* 弹窗 meta 信息 */
.bm-meta-info {
  display: flex; gap: 16px;
  padding: 8px 0 0;
  font-size: 11px; color: #9ca3af;
}

/* 侧边栏底部 */
.bm-sidebar-footer {
  border-top: 1px solid rgba(0, 0, 0, 0.06);
  padding: 8px 12px;
  flex-shrink: 0;
}
.bm-sidebar-footer-btn {
  display: flex; align-items: center; gap: 8px;
  width: 100%;
  padding: 8px 10px;
  font-size: 13px; font-weight: 550;
  color: #414c3c;
  border-radius: 6px;
}
.bm-sidebar-footer-btn:hover { background: #fffefb; color: #34563e; }
.bm-tag-count {
  margin-left: auto;
  font-size: 12px; font-weight: 500;
  color: #747b6d;
  background: transparent;
}

/* 标签管理弹窗 */
.bm-tag-add-row {
  display: flex; gap: 8px; margin-bottom: 14px;
}
.bm-tag-add-input { flex: 1; }
.bm-tag-list {
  max-height: 320px;
  overflow-y: auto;
  display: flex; flex-direction: column; gap: 6px;
}
.bm-tag-empty {
  text-align: center; padding: 24px 0;
  font-size: 13px; color: #9ca3af;
}
.bm-tag-row {
  display: flex; align-items: center; gap: 8px;
  padding: 8px 10px;
  background: rgba(248, 250, 252, 0.8);
  border: 1px solid rgba(229, 231, 235, 0.6);
  border-radius: 8px;
  transition: border-color 0.15s;
}
.bm-tag-row:hover { border-color: #a7b89c; }
.bm-tag-row-name {
  font-size: 13px; font-weight: 600; color: #1f2937;
}
.bm-tag-row-count {
  font-size: 11px; color: #9ca3af;
}
.bm-tag-edit-input { flex: 1; }
.bm-tag-icon-btn {
  display: flex; align-items: center; justify-content: center;
  width: 28px; height: 28px;
  border-radius: 6px;
  color: #64748b;
  transition: all 0.15s;
}
.bm-tag-icon-btn:hover {
  background: rgba(0, 0, 0, 0.06);
  color: #1f2937;
}
.bm-tag-icon-btn.bm-save { color: #059669; }
.bm-tag-icon-btn.bm-save:hover { background: rgba(5, 150, 105, 0.1); }
.bm-tag-icon-btn.bm-del:hover { background: rgba(225, 29, 72, 0.1); color: #e11d48; }
.bm-new-tag-input { flex: 1; }

/* 弹窗拖拽图片区 */
.bm-dropzone {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  border: 2px dashed rgba(148, 163, 184, 0.4);
  border-radius: 10px;
  background: rgba(248, 250, 252, 0.6);
  display: flex; align-items: center; justify-content: center;
  cursor: pointer;
  transition: all 0.2s;
  overflow: hidden;
}
.bm-dropzone:hover {
  border-color: #a7b89c;
  background: #f4f7f1;
}
.bm-dropzone-active {
  border-color: #3d6a4c !important;
  background: #e7eee4 !important;
  border-style: solid;
}
.bm-dropzone-filled {
  border-style: solid;
  border-color: #c5d0bc;
}
.bm-dropzone-preview {
  width: 100%; height: 100%;
  object-fit: cover;
}
.bm-dropzone-placeholder {
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  color: #94a3b8;
}
.bm-dropzone-placeholder span {
  font-size: 13px; font-weight: 500;
}
.bm-dropzone-hint {
  font-size: 11px !important; font-weight: 400 !important; opacity: 0.7;
}
.bm-dropzone-clear {
  position: absolute; top: 6px; right: 6px;
  display: flex; align-items: center; justify-content: center;
  width: 26px; height: 26px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.5);
  color: #fff;
  transition: background 0.15s;
}
.bm-dropzone-clear:hover { background: rgba(225, 29, 72, 0.8); }
.bm-dropzone-loading {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  background: rgba(0, 0, 0, 0.4);
}

/* 缩略图类型选择 */
.bm-thumb-type-row {
  display: flex; gap: 8px; margin-top: 4px;
}
.bm-thumb-type-opt {
  flex: 1;
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  padding: 10px 4px;
  border: 1.5px solid rgba(229, 231, 235, 0.8);
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.15s;
  color: #9ca3af;
  font-size: 12px; font-weight: 500;
}
.bm-thumb-type-opt:hover { border-color: #a7b89c; color: #515c4b; }
.bm-thumb-type-opt.active {
  border-color: #456748;
  background: #fffefb;
  box-shadow: inset 0 0 0 1px #456748;
  color: #34563e;
}

/* 详情头部 */
.bm-detail-head {
  padding: 22px 22px 8px;
  display: flex; align-items: flex-end; justify-content: space-between; gap: 12px;
  color: #233d2e;
}

/* 字段标签 */
.bm-field-label {
  display: block;
  font-size: 13px; font-weight: 550;
  color: #65735c;
  margin-bottom: 6px;
}

/* 输入框 */
.bm-input {
  width: 100%;
  padding: 9px 12px;
  font-size: 14px;
  color: #233d2e;
  background: #fff;
  border: 1px solid #d6d7ce;
  border-radius: 8px;
  outline: none;
}
.bm-input:focus { border-color: #3d6a4c; box-shadow: 0 0 0 3px #34563e14; }

/* 弹窗 */
.bm-modal {
  background: #faf9f4;
  border-radius: 12px;
  box-shadow: 0 18px 48px -18px rgba(35, 61, 46, 0.35);
  padding: 22px;
  width: min(380px, calc(100vw - 32px));
  color: #233d2e;
}
.bm-modal-lg { width: min(520px, calc(100vw - 32px)); }
.bm-modal-title { font-size: 17px; font-weight: 650; color: #233d2e; margin-bottom: 16px; }
.bm-modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 20px; }
.bm-btn-ghost {
  padding: 8px 14px; font-size: 13px; font-weight: 500;
  color: #515c4b; border-radius: 7px;
}
.bm-btn-ghost:hover { background: #e9ebe2; }
.bm-btn-primary {
  padding: 8px 16px; font-size: 13px; font-weight: 600;
  color: #fff; border-radius: 7px; background: #34563e;
}
.bm-btn-primary:hover { background: #264431; box-shadow: none; transform: none; }

/* 滚动条 */
.bm-scroll::-webkit-scrollbar { width: 6px; height: 6px; }
.bm-scroll::-webkit-scrollbar-track { background: transparent; }
.bm-scroll::-webkit-scrollbar-thumb { background: rgba(156, 163, 175, 0.4); border-radius: 3px; }
.bm-scroll::-webkit-scrollbar-thumb:hover { background: rgba(156, 163, 175, 0.6); }
</style>
