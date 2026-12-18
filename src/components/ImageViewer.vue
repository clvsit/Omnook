<template>
  <section ref="workspaceEl" class="im-workspace">
    <header class="im-topbar">
      <button type="button" class="im-mobile-folders" :aria-expanded="folderPanelOpen" aria-controls="image-folders" aria-label="展开或收起目录" @click="folderPanelOpen = !folderPanelOpen"><FolderInput :size="19" /></button>
      <h1 class="im-brand">图片管理<span>{{ libraryImageCount }}</span></h1>
      <label class="im-search">
        <Search :size="18" />
        <input v-model="searchQuery" type="search" aria-label="搜索图片" placeholder="搜索标题、文件名或备注…" />
      </label>
      <button type="button" class="im-upload-btn" :disabled="uploading" @click="triggerUpload">
        <Upload :size="17" />{{ uploading ? '上传中…' : '上传图片' }}
      </button>
    </header>

    <div v-if="activityError" class="im-notice" role="alert">
      <span>{{ activityError }}</span><button type="button" @click="refreshActivity">重试</button>
    </div>
    <div v-if="loadError" class="im-notice">
      <span>{{ loadError }}</span>
      <button type="button" @click="loadError = ''">关闭</button>
    </div>

    <div class="im-root flex">
      <!-- 左：目录树 -->
      <aside id="image-folders" class="im-panel w-64 flex-shrink-0 flex flex-col" :class="{ 'is-open': folderPanelOpen }">
        <div class="im-sidebar-head">
          <span>本地文件夹</span>
          <button type="button" class="im-add-btn" title="新建目录" @click="openFolderDialog(null)"><Plus :size="18" /></button>
        </div>
        <div class="flex-1 overflow-y-auto im-scroll p-2.5">
          <button type="button"
            class="im-cat-item im-cat-all"
            :class="{ 'im-cat-active': !collection && selectedFolderId === ALL_FOLDER_ID }"
            @click="selectFolder(ALL_FOLDER_ID)"
          >
            <div class="flex min-w-0 flex-1 items-center gap-2.5">
              <Images :size="18" class="im-cat-all-icon" />
              <div class="min-w-0 flex-1">
                <h3 class="im-cat-name">全部图片</h3>

              </div>
            </div>
            <span class="im-count-pill">{{ libraryImageCount }}</span>
          </button>
          <button v-for="item in collections" :key="item.key" type="button" class="im-cat-item"
            :class="{ 'im-cat-active': collection === item.key }" @click="selectCollection(item.key)">
            <component :is="item.icon" :size="18" />
            <span class="im-cat-name flex-1 text-left">{{ item.name }}</span>
            <span class="im-count-pill">{{ activity[item.key].length }}</span>
          </button>
          <p class="im-folder-label">目录 <span>{{ folders.length }}</span></p>

          <div v-if="folders.length === 0" class="im-empty im-empty-compact">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
            </svg>
            <p>暂无目录</p>
            <span>点击右上角新建</span>
          </div>

          <ImageFolderNode
            v-for="folder in folderTree"
            :key="folder.id"
            :folder="folder"
            :selected-id="selectedFolderId"
            @select="selectFolder"
            @add-child="(parentId) => openFolderDialog(null, parentId)"
            @edit="openFolderDialog"
            @delete="confirmDeleteFolder"
          />
        </div>
      </aside>

      <!-- 主区域：图库 -->
      <section
        class="im-panel im-gallery-panel min-w-0 flex-1 flex-col"
        @dragover.prevent="onGalleryDragOver"
        @dragleave.prevent="onGalleryDragLeave"
        @drop.prevent="onGalleryDrop"
      >
        <div class="im-gallery-heading">
          <div class="im-heading-line">
            <h2>{{ collectionName || (selectedFolderId === ALL_FOLDER_ID ? '全部图片' : selectedFolderLabel) }}</h2>
            <span>{{ imageTotal.toLocaleString() }} 张图片</span>
            <LibraryPagination label="图片" unit="张" v-model:page="page" v-model:page-size="pageSize"
              :page-count="pageCount" :disabled="loading || loadingMore" />
          </div>
          <nav v-if="collection || breadcrumb.length" class="im-breadcrumb" aria-label="目录路径">
            <button type="button" @click="selectFolder(ALL_FOLDER_ID)">全部图片</button>
            <template v-if="collection"><ChevronRight :size="12" />{{ collectionName }}</template>
            <template v-for="item in breadcrumb" :key="item.id">
              <ChevronRight :size="12" /><button type="button" @click="selectFolder(item.id)">{{ item.name }}</button>
            </template>
          </nav>
        </div>
        <div class="im-gallery-toolbar">
          <div class="im-folder-tabs" aria-label="快捷目录">
            <button type="button" :class="{ 'is-active': !collection && selectedFolderId === ALL_FOLDER_ID }" @click="selectFolder(ALL_FOLDER_ID)">全部</button>
            <button v-for="item in collections" :key="item.key" type="button" :class="{ 'is-active': collection === item.key }" @click="selectCollection(item.key)">{{ item.name }}</button>
            <button v-for="folder in folderTree" :key="folder.id" type="button" :class="{ 'is-active': selectedFolderId === folder.id }" @click="selectFolder(folder.id)">{{ folder.name }}</button>
          </div>
          <div class="im-toolbar-actions">
          <button v-if="collection === 'history' && activity.history.length" type="button" class="im-tool-btn" @click="clearHistory">清空记录</button>
          <label class="im-view-control">
            <ArrowDownWideNarrow :size="15" />
            <select v-model="sortMode" aria-label="图片排序">
              <option value="recent">{{ collection === 'history' ? '最近浏览' : collection === 'favorites' ? '最近收藏' : '最近添加' }}</option>
              <option value="name">名称</option>
              <option value="size">文件大小</option>
            </select>
          </label>
          <label class="im-view-control">
            <Grid2X2 :size="15" />
            <select v-model="gridSize" aria-label="缩略图尺寸">
              <option value="compact">小</option>
              <option value="comfortable">中</option>
              <option value="large">大</option>
            </select>
          </label>
          <button type="button" class="im-select-mode-btn" :class="{ 'is-active': selectionMode }" @click="toggleSelectionMode">
            <CheckSquare :size="16" />{{ selectionMode ? '退出多选' : '多选' }}
          </button>
          <button type="button" class="im-theater-trigger" :disabled="!filteredImages.length" @click="openTheater()">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="m9 7 8 5-8 5V7Z" />
              <rect x="3" y="3" width="18" height="18" rx="3" />
            </svg>
            影院模式
          </button>
          <RouterLink class="im-select-mode-btn inline-flex items-center" :to="{ name: 'comics' }">漫画</RouterLink>
          </div>
        </div>

        <div v-if="selectionMode" class="im-selection-bar" role="toolbar" aria-label="批量图片操作">
          <span>已选 <strong>{{ selectedCount }}</strong> 张</span>
          <button type="button" :disabled="!selectedCount" @click="openMoveDialog(selectedIds)"><FolderInput :size="16" />移动</button>
          <button type="button" :disabled="selectedCount !== 1" @click="editSelectedImage"><Pencil :size="15" />编辑标题</button>
          <button type="button" :disabled="!selectedCount" @click="createComicFromSelection">创建漫画</button>
          <button type="button" class="danger" :disabled="!selectedCount" @click="confirmDeleteSelected"><Trash2 :size="15" />删除</button>
          <button type="button" :disabled="loading || loadingMore" @click="selectAllVisible">{{ loadingMore ? '加载中…' : '全选结果' }}</button>
          <button type="button" @click="clearSelection">清空</button>
        </div>

        <div ref="galleryEl" @scroll.passive="scheduleGrid" class="im-gallery-scroll relative min-h-0 flex-1 overflow-y-auto im-scroll" :class="{ 'has-selection': selectionMode }">
          <div v-if="galleryDragOver && canDirectUpload" class="im-drop-overlay">
            <p>释放以上传到「{{ selectedFolderLabel }}」</p>
          </div>

          <button
            v-for="child in visibleChildFolders"
            :key="child.id"
            type="button"
            class="im-subfolder-row"
            @click="selectFolder(child.id)"
          >
            <span class="im-subfolder-icon">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
              </svg>
            </span>
            <span class="min-w-0 flex-1 text-left">
              <span class="block truncate text-sm font-semibold text-slate-800">{{ child.name }}</span>
              <span class="mt-0.5 block text-xs text-slate-400">{{ child.totalImageCount || 0 }} 张 · {{ child.childCount || 0 }} 个子目录</span>
            </span>
          </button>

          <div v-if="loading || (loadingMore && !pageImages.length)" class="im-empty">
            <p>正在加载</p>
          </div>
          <div v-else-if="!filteredImages.length && !visibleChildFolders.length" class="im-empty">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
            </svg>
            <p>{{ searchQuery ? '无匹配结果' : collection === 'history' ? '暂无浏览记录' : collection ? '还没有收藏图片' : '暂无图片' }}</p>
            <span v-if="collection">{{ collection === 'history' ? '查看图片详情或全屏浏览后，最近 200 张图片会出现在这里。' : '点击图片上的爱心即可收藏。' }}</span>
            <span v-else>{{ canDirectUpload ? '点击右上角或拖拽上传' : folders.length ? '点击右上角并选择目录上传' : '请先在左侧创建目录' }}</span>
          </div>

          <div v-if="pageImages.length" ref="gridEl" class="im-image-grid" :style="{ height: metrics.height + 'px' }">
            <article
              v-for="{ image, style } in windowImages"
              :style="style"
              :key="image.id"
              class="im-card"
              :class="{
                'im-card-active': previewId === image.id && !selectionMode,
                'im-card-selected': selectedIdSet.has(image.id),
              }"
              @click="handleImageClick(image)"
              @dblclick.stop="!selectionMode && openLightbox(image)"
            >
              <div class="im-card-thumb">
                <button type="button" class="im-photo-hit" :aria-label="`${selectionMode ? '选择' : '查看'} ${image.title}`" @click.stop="handleImageClick(image)"></button>
                <img :src="imageUrl(image, 'thumbnail')" :alt="image.title" loading="lazy" decoding="async" @load="onImageLoad(image, $event)" />
                <label class="im-check" :class="{ 'is-visible': selectionMode }" @click.stop>
                  <input type="checkbox" :checked="selectedIdSet.has(image.id)" :aria-label="`选择 ${image.title}`" @change="toggleImageSelection(image)" />
                </label>
                <button type="button" class="im-heart" :aria-pressed="favoriteIds.has(image.id)"
                  :aria-label="(favoriteIds.has(image.id) ? '取消收藏 ' : '收藏 ') + image.title"
                  @click.stop="toggleFavorite(image.id)" @dblclick.stop>
                  <Heart :size="17" :fill="favoriteIds.has(image.id) ? 'currentColor' : 'none'" />
                </button>
                <button type="button" class="im-quick-view" title="全屏查看" @click.stop="openLightbox(image)">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M8 3H3v5m13-5h5v5M8 21H3v-5m13 5h5v-5" />
                  </svg>
                </button>
              </div>
              <div class="im-card-body">
                <h3 class="im-card-title">{{ image.title }}</h3>
                
                <div class="im-card-meta">
                  <span>{{ formatSize(image.fileSize) }}</span>
                  <span>{{ folderPath(image.folderId) }}</span>
                </div>
              </div>
            </article>
          </div>
          <button v-if="imageLoadError" class="im-mini-btn im-load-more" @click="images.length ? loadImages(true) : loadImages()">加载失败，点击重试</button>
        </div>
        <footer class="im-gallery-footer"><span>本页 {{ pageImages.length }} 张 · 共 {{ imageTotal }} 张</span><span>{{ selectionMode ? '点击图片选择 · Esc 退出' : '单击查看详情 · 双击全屏浏览' }}</span></footer>
        <input ref="uploadInput" type="file" accept="image/*" multiple class="hidden" @change="onFilesSelected" />
      </section>

      <!-- 按需显示的详情抽屉 -->
      <section v-if="previewImage && !selectionMode" class="im-panel im-details-drawer flex flex-col">
          <div class="im-panel-head im-grad-rose">
            <div class="flex min-w-0 items-center gap-2.5">
              <div class="im-icon-chip">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                </svg>
              </div>
              <div class="min-w-0">
                <h2 class="im-panel-title truncate">查看图片</h2>
                <p class="im-panel-sub truncate">
                  <button type="button" class="im-crumb" @click="selectFolder(ALL_FOLDER_ID)">全部</button>
                  <span v-for="item in breadcrumb" :key="item.id">
                    <span class="im-crumb-sep">/</span>
                    <button type="button" class="im-crumb" @click="selectFolder(item.id)">{{ item.name }}</button>
                  </span>
                  <span class="im-crumb-sep">·</span>
                  {{ previewIndex + 1 }} / {{ imageTotal }}
                </p>
              </div>
            </div>
            <div class="flex items-center gap-2">
              <button type="button" class="im-tool-btn" :aria-pressed="favoriteIds.has(previewId)" @click="toggleFavorite(previewId)">{{ favoriteIds.has(previewId) ? '取消收藏' : '收藏' }}</button>
              <button type="button" class="im-tool-btn" :disabled="previewIndex <= 0" @click="previewPrev">上一张</button>
              <button type="button" class="im-tool-btn" :disabled="loadingMore || (!hasMore && previewIndex >= filteredImages.length - 1)" @click="previewNext">下一张</button>
              <button type="button" class="im-save-btn" :disabled="saving || !hasUnsavedChanges" @click="saveImage">
                {{ saving ? '保存中' : '保存' }}
              </button>
              <button type="button" class="im-tool-btn im-close-btn" title="关闭详情" @click="closePreview">×</button>
            </div>
          </div>

          <div class="flex-1 overflow-y-auto im-scroll">
            <div class="space-y-5 p-4">
              <div class="im-preview-stage" @dblclick="lightboxVisible = true">
                <img :src="imageUrl(previewImage, 'preview')" decoding="async" :alt="previewImage.title" />
                <button type="button" class="im-expand-btn" title="全屏查看" @click="lightboxVisible = true">
                  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                  </svg>
                </button>
              </div>
              <div class="space-y-4">
                <div>
                  <label class="im-field-label">标题</label>
                  <input v-model="editForm.title" class="im-input" @input="onFormChange" />
                </div>
                <div>
                  <label class="im-field-label">所在目录</label>
                  <select v-model="editForm.folderId" class="im-input" @change="onFormChange">
                    <option v-for="folder in folderSelectOptions" :key="folder.id" :value="folder.id">{{ folder.label }}</option>
                  </select>
                </div>
                <div>
                  <label class="im-field-label">备注</label>
                  <textarea v-model="editForm.description" rows="4" class="im-input" placeholder="记录这张图的用途或来源" @input="onFormChange"></textarea>
                </div>
                <div class="im-meta-box">
                  <div class="im-meta-row"><span>文件</span><strong>{{ previewImage.originalName }}</strong></div>
                  <div class="im-meta-row"><span>大小</span><strong>{{ formatSize(previewImage.fileSize) }}</strong></div>
                  <div class="im-meta-row"><span>添加</span><strong>{{ formatDate(previewImage.createdAt) }}</strong></div>
                </div>
                <div class="flex flex-wrap gap-2">
                  <a class="im-mini-btn" :href="imageUrl(previewImage)" :download="previewImage.originalName || previewImage.title">下载</a>
                  <button type="button" class="im-mini-btn im-danger-text" @click="confirmDeleteImage(previewImage)">删除</button>
                </div>
                <p v-if="hasUnsavedChanges" class="im-unsaved">有未保存的修改</p>
              </div>
            </div>
          </div>
      </section>
    </div>

    <Teleport to="body">
    <div v-if="lightboxVisible && previewImage" class="im-theater" @wheel.prevent="onTheaterWheel">
      <div class="im-theater-head">
        <div class="min-w-0">
          <p class="truncate">{{ previewImage.title }}</p>
          <span>{{ folderPath(previewImage.folderId) }} · {{ previewIndex + 1 }} / {{ imageTotal }}</span>
        </div>
        <div class="im-theater-head-actions">
          <button type="button" :aria-pressed="favoriteIds.has(previewId)" :aria-label="favoriteIds.has(previewId) ? '取消收藏' : '收藏'" @click="toggleFavorite(previewId)">
            <Heart :size="17" :fill="favoriteIds.has(previewId) ? 'currentColor' : 'none'" />
          </button>
          <button type="button" class="im-theater-text" title="删除这张图片" @click="confirmDeleteImage(previewImage)">删除</button>
          <a :href="imageUrl(previewImage)" :download="previewImage.originalName || previewImage.title">下载</a>
          <button type="button" title="关闭影院模式" @click="closeTheater">×</button>
        </div>
      </div>

      <div class="im-theater-stage">
        <button type="button" class="im-theater-nav left" title="上一张" @click="theaterPrev">‹</button>
        <div class="im-theater-image-wrap">
          <img :key="previewImage.id" class="im-theater-image" :src="imageUrl(previewImage, 'preview')" decoding="async" :alt="previewImage.title" />
        </div>
        <button type="button" class="im-theater-nav right" title="下一张" @click="theaterNext">›</button>
      </div>

      <div class="im-theater-footer">
        <div class="im-slideshow-controls">
          <button type="button" class="im-play-button" :class="{ 'is-playing': slideshowPlaying }" @click="toggleSlideshow">
            <svg v-if="slideshowPlaying" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1" /><rect x="14" y="5" width="4" height="14" rx="1" /></svg>
            <svg v-else viewBox="0 0 24 24" fill="currentColor"><path d="m8 5 11 7-11 7V5Z" /></svg>
            {{ slideshowPlaying ? '暂停播放' : '幻灯片播放' }}
          </button>
          <label>
            每张
            <select v-model.number="slideshowInterval">
              <option :value="3">3 秒</option>
              <option :value="5">5 秒</option>
              <option :value="8">8 秒</option>
              <option :value="12">12 秒</option>
            </select>
          </label>
          <span class="im-theater-hint">方向键或滚轮切换 · 空格播放/暂停 · Delete 删除 · Esc 退出</span>
        </div>
        <div v-if="slideshowPlaying" :key="`${previewImage.id}-${slideshowInterval}`" class="im-slideshow-progress" :style="{ '--slide-duration': `${slideshowInterval}s` }"><span></span></div>
        <div ref="filmstripEl" class="im-filmstrip im-scroll" @scroll.passive="onFilmstripScroll">
          <div class="im-filmstrip-track" :style="{ width: filteredImages.length * 80 + 'px' }">
          <button
            v-for="{ image, index } in filmstripImages"
            :style="{ position: 'absolute', left: index * 80 + 'px' }"
            :key="image.id"
            type="button"
            :class="{ 'is-active': image.id === previewId }"
            :title="image.title"
            @click="selectTheaterImage(image)"
          >
            <img :src="imageUrl(image, 'thumbnail')" :alt="image.title" loading="lazy" />
          </button>
          </div>
        </div>
      </div>
    </div>
    </Teleport>

    <div v-if="folderDialog.visible" class="im-modal-mask" @click="folderDialog.visible = false">
      <div class="im-modal" @click.stop>
        <h3>{{ folderDialog.targetId ? '编辑目录' : '新建目录' }}</h3>
        <div class="space-y-3">
          <div>
            <label class="im-field-label">目录名称</label>
            <input v-model="folderDialog.name" ref="folderInput" class="im-input" placeholder="例如：旅行、截图、素材" @keyup.enter="saveFolder" />
          </div>
          <div>
            <label class="im-field-label">上级目录</label>
            <select v-model="folderDialog.parentId" class="im-input">
              <option value="">无（根目录）</option>
              <option v-for="folder in folderParentOptions" :key="folder.id" :value="folder.id">{{ folder.label }}</option>
            </select>
          </div>
        </div>
        <div class="im-modal-actions">
          <button type="button" class="im-btn-ghost" @click="folderDialog.visible = false">取消</button>
          <button type="button" class="im-btn-primary" @click="saveFolder">保存</button>
        </div>
      </div>
    </div>

    <div v-if="uploadTargetDialog.visible" class="im-modal-mask" @click="uploadTargetDialog.visible = false">
      <div class="im-modal" @click.stop>
        <h3>选择上传目录</h3>
        <label class="im-field-label">图片将上传到</label>
        <select v-model="uploadTargetDialog.folderId" class="im-input">
          <option v-for="folder in folderSelectOptions" :key="folder.id" :value="folder.id">{{ folder.label }}</option>
        </select>
        <div class="im-modal-actions">
          <button type="button" class="im-btn-ghost" @click="uploadTargetDialog.visible = false">取消</button>
          <button type="button" class="im-btn-primary" @click="confirmUploadTarget">继续选择图片</button>
        </div>
      </div>
    </div>

    <div v-if="moveDialog.visible" class="im-modal-mask" @click="moveDialog.visible = false">
      <div class="im-modal" @click.stop>
        <h3>移动到目录</h3>
        <label class="im-field-label">目标目录</label>
        <select v-model="moveDialog.folderId" class="im-input">
          <option v-for="folder in folderSelectOptions" :key="folder.id" :value="folder.id">{{ folder.label }}</option>
        </select>
        <div class="im-modal-actions">
          <button type="button" class="im-btn-ghost" @click="moveDialog.visible = false">取消</button>
          <button type="button" class="im-btn-primary" @click="saveMove">移动</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { useLibraryPageSize } from '../composables/useLibraryPageSize.js'
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { updateImagePrefix } from '../composables/imagePageUpdates.js'
import LibraryPagination from './LibraryPagination.vue'
import { usePagedImages } from '../composables/usePagedImages.js'
import { useImageActivity } from '../composables/useImageActivity.js'
import { Heart, History } from '@lucide/vue'
import { useImageGridWindow } from '../composables/useImageGridWindow.js'
import { applyRouteQuery } from '../composables/useRouteSearch.js'
import { MEDIA_API_BASE } from '../api/client.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'
import { confirmDialog } from '../composables/appDialog.js'
import ImageFolderNode from './ImageFolderNode.vue'
import { Images, Search, Upload, Plus, ChevronRight, ArrowDownWideNarrow, Grid2X2, CheckSquare, FolderInput, Pencil, Trash2 } from '@lucide/vue'

const workspaceEl = ref(null)
useVisualHeight(workspaceEl)
const router = useRouter()

const API_BASE = MEDIA_API_BASE
const ALL_FOLDER_ID = '__all__'
const { activity, favoriteIds, activityError, changeActivity, refreshActivity } = useImageActivity()
const collection = ref('')
const collections = [
  { key: 'favorites', name: '我的收藏', icon: Heart },
  { key: 'history', name: '最近浏览', icon: History },
]
const collectionName = computed(() => collections.find(item => item.key === collection.value)?.name)

const folders = ref([])

const selectedFolderId = ref(ALL_FOLDER_ID)
const selectedIds = ref([])
const searchQuery = ref('')
applyRouteQuery(searchQuery)
const sortMode = ref('recent')
const gridSize = ref('comfortable')
const selectionMode = ref(false)
const folderPanelOpen = ref(false)

const loadError = ref('')
const uploading = ref(false)
const saving = ref(false)
const galleryDragOver = ref(false)
const lightboxVisible = ref(false)
const slideshowPlaying = ref(false)
const slideshowInterval = ref(5)
const hasUnsavedChanges = ref(false)

const uploadInput = ref(null)
const pendingUploadFolderId = ref('')
const folderInput = ref(null)
const filmstripEl = ref(null)
const previewId = ref(null)
let slideshowTimer = 0
let theaterWheelTimer = 0
let theaterWheelLocked = false

const folderDialog = reactive({ visible: false, targetId: null, name: '', parentId: '' })
const uploadTargetDialog = reactive({ visible: false, folderId: '' })
const editForm = reactive({ title: '', description: '', folderId: '' })
const moveDialog = reactive({ visible: false, ids: [], folderId: '' })

const selectedIdSet = computed(() => new Set(selectedIds.value))
const selectedCount = computed(() => selectedIds.value.length)
const canDirectUpload = computed(() => Boolean(selectedFolderId.value && selectedFolderId.value !== ALL_FOLDER_ID))
const selectedFolderLabel = computed(() => {
  if (selectedFolderId.value === ALL_FOLDER_ID) return '全部图片'
  return folders.value.find(folder => folder.id === selectedFolderId.value)?.name || '当前目录'
})
const folderTree = computed(() => buildFolderTree(folders.value))
const folderSelectOptions = computed(() => flattenFolderOptions(folderTree.value))
const folderParentOptions = computed(() => {
  const blocked = new Set(descendantIds(folderDialog.targetId))
  if (folderDialog.targetId) blocked.add(folderDialog.targetId)
  return folderSelectOptions.value.filter(folder => !blocked.has(folder.id))
})
const breadcrumb = computed(() => ancestorChain(selectedFolderId.value))
const visibleChildFolders = computed(() => {
  if (searchQuery.value.trim() || selectedFolderId.value === ALL_FOLDER_ID) return []
  return folders.value
    .filter(folder => (folder.parentId || null) === selectedFolderId.value)
    .sort((a, b) => a.name.localeCompare(b.name, 'zh'))
})
const page = ref(1)
const pageSize = useLibraryPageSize('images')
const { images, total: imageTotal, hasMore, loading, loadingMore, error: imageLoadError,
  loadImages, loadAll, cancel: cancelImages, remove: removeImages } = usePagedImages(async (offset, limit, signal) => {
  const remaining = page.value * pageSize.value - offset
  const params = new URLSearchParams({ offset, limit: remaining > 0 ? Math.min(remaining, limit) : limit, keyword: searchQuery.value.trim(), sort: sortMode.value })
  if (selectedFolderId.value !== ALL_FOLDER_ID) params.set('folderId', selectedFolderId.value)
  if (collection.value) params.set('collection', collection.value)
  return parseResponse(await fetch(`${API_BASE}/api/image?${params}`, { signal }))
})
const filteredImages = computed(() => images.value)
const pageCount = computed(() => Math.max(1, Math.ceil(imageTotal.value / pageSize.value)))
const pageImages = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredImages.value.slice(start, start + pageSize.value)
})
watch(pageSize, (size, previous) => {
  page.value = Math.floor((page.value - 1) * previous / size) + 1
}, { flush: 'sync' })

// Keep the loaded sequence for cross-page selection and fullscreen navigation.
watch([page, pageSize, imageTotal, () => images.value.length, loading], () => {
  if (loading.value) return
  if (page.value > pageCount.value) page.value = pageCount.value
  const end = Math.min(page.value * pageSize.value, imageTotal.value)
  if (images.value.length < end && hasMore.value && !imageLoadError.value) loadImages(true)
})

function createComicFromSelection() {
  const comicImages = filteredImages.value
    .filter(image => selectedIdSet.value.has(image.id))
    .map(({ id, title, originalName, imageVersion }) => ({ id, title, originalName, imageVersion }))
  router.push({ name: 'comics', query: { new: '1' }, state: { comicImages } })
}
const libraryImageCount = computed(() => folders.value.reduce((sum, folder) => sum + (folder.imageCount || 0), 0))
const { galleryEl, gridEl, metrics, windowImages, scheduleGrid, resetGrid, onImageLoad } =
  useImageGridWindow(pageImages, gridSize)
watch([page, pageSize], resetGrid, { flush: 'post' })
const filmstripStart = ref(0)
const filmstripImages = computed(() => {
  const start = Math.max(0, filmstripStart.value - 4)
  return filteredImages.value.slice(start, start + 40).map((image, i) => ({ image, index: start + i }))
})
let imageSearchTimer
let libraryReady = false
watch([selectedFolderId, collection, searchQuery, sortMode], () => {
  clearTimeout(imageSearchTimer)
  cancelImages()
  page.value = 1
  hasMore.value = false
  imageTotal.value = 0
  images.value = []
  previewId.value = null
  selectedIds.value = []
  resetGrid()
  loadError.value = ''
  if (libraryReady) imageSearchTimer = setTimeout(() => loadImages(), searchQuery.value.trim() ? 220 : 0)
}, { flush: 'sync' })
watch(imageLoadError, error => { loadError.value = error })
const previewImage = computed(() => filteredImages.value.find(image => image.id === previewId.value) || null)
const previewIndex = computed(() => filteredImages.value.findIndex(image => image.id === previewId.value))

function buildFolderTree(list) {
  const grouped = new Map()
  list.forEach((folder) => {
    const parentId = folder.parentId || ''
    if (!grouped.has(parentId)) grouped.set(parentId, [])
    grouped.get(parentId).push(folder)
  })
  const attach = (parentId) => (grouped.get(parentId) || [])
    .slice()
    .sort((a, b) => a.name.localeCompare(b.name, 'zh'))
    .map((folder) => ({ ...folder, children: attach(folder.id) }))
  return attach('')
}

function flattenFolderOptions(nodes, depth = 0) {
  const rows = []
  nodes.forEach((folder) => {
    rows.push({ id: folder.id, name: folder.name, label: `${'　'.repeat(depth)}${folder.name}` })
    rows.push(...flattenFolderOptions(folder.children || [], depth + 1))
  })
  return rows
}

function descendantIds(folderId) {
  if (!folderId) return []
  const grouped = new Map()
  folders.value.forEach((folder) => {
    const parentId = folder.parentId || ''
    if (!grouped.has(parentId)) grouped.set(parentId, [])
    grouped.get(parentId).push(folder.id)
  })
  const result = []
  const stack = [...(grouped.get(folderId) || [])]
  while (stack.length) {
    const current = stack.pop()
    result.push(current)
    stack.push(...(grouped.get(current) || []))
  }
  return result
}

function ancestorChain(folderId) {
  const chain = []
  const seen = new Set()
  let current = folders.value.find(folder => folder.id === folderId)
  while (current && !seen.has(current.id)) {
    seen.add(current.id)
    chain.unshift(current)
    current = folders.value.find(folder => folder.id === current.parentId)
  }
  return chain
}

function folderPath(folderId) {
  return ancestorChain(folderId).map(folder => folder.name).join(' / ') || '未分类'
}

function imageUrl(image, kind = 'file') {
  return `${API_BASE}/api/image/${encodeURIComponent(image.id)}/${kind}?v=${encodeURIComponent(image.imageVersion || '')}`
}

function formatSize(bytes) {
  const size = Number(bytes) || 0
  if (!size) return ''
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

function formatDate(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function detailOf(error, fallback) {
  return error?.message || fallback
}

async function parseResponse(response) {
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || '请求失败')
  return data
}

async function loadFolders() {
  const data = await parseResponse(await fetch(`${API_BASE}/api/image/folders`))
  folders.value = data.folders || []
}

async function reload() {
  loading.value = true
  loadError.value = ''
  libraryReady = false
  try {
    await Promise.all([loadFolders(), refreshActivity()])
    const saved = activity.value.folder
    selectedFolderId.value = saved === ALL_FOLDER_ID || folders.value.some(folder => folder.id === saved) ? saved : ALL_FOLDER_ID
    await loadImages()
  } catch (error) {
    loadError.value = detailOf(error, '无法连接图片服务')
  } finally { libraryReady = true; loading.value = false }
}

function selectFolder(folderId) {
  collection.value = ''
  folderPanelOpen.value = false
  selectedFolderId.value = folderId
  selectedIds.value = []
  selectionMode.value = false
  previewId.value = null
  changeActivity('folder', folderId)
}

function selectCollection(key) {
  if (hasUnsavedChanges.value && !window.confirm('有尚未保存的修改，确定切换图片列表吗？')) return
  folderPanelOpen.value = false
  selectedFolderId.value = ALL_FOLDER_ID
  sortMode.value = 'recent'
  collection.value = key
  selectionMode.value = false
}

function toggleFavorite(id) {
  changeActivity(favoriteIds.value.has(id) ? 'unfavorite' : 'favorite', id)
}

async function clearHistory() {
  if (await confirmDialog({ title: '清空浏览记录', message: '所有设备的图片浏览记录都会清空，图片和收藏会保留。', confirmText: '清空记录', cancelText: '取消', tone: 'danger' })) {
    changeActivity('clear')
  }
}

function selectImage(image) {
  previewId.value = image?.id || null
}

function handleImageClick(image) {
  if (selectionMode.value) {
    const ids = new Set(selectedIds.value)
    if (ids.has(image.id)) ids.delete(image.id)
    else ids.add(image.id)
    selectedIds.value = [...ids]
    return
  }
  if (hasUnsavedChanges.value && previewId.value !== image.id && !window.confirm('有尚未保存的修改，确定查看其他图片吗？')) return
  selectImage(image)
}

function openLightbox(image) {
  openTheater(image)
}

function openTheater(image = null) {
  const target = image || pageImages.value.find(item => item.id === previewId.value) || pageImages.value[0]
  if (!target) return
  previewId.value = target.id
  selectionMode.value = false
  selectedIds.value = []
  lightboxVisible.value = true
}

function closeTheater() {
  lightboxVisible.value = false
  slideshowPlaying.value = false
  window.clearTimeout(slideshowTimer)
}

async function theaterNext() {
  if (loadingMore.value) return
  if (previewIndex.value >= filteredImages.value.length - 1 && hasMore.value && !await loadImages(true)) return
  if (!filteredImages.value.length) return
  previewId.value = previewIndex.value >= filteredImages.value.length - 1
    ? filteredImages.value[0].id
    : filteredImages.value[previewIndex.value + 1].id
}

async function theaterPrev() {
  if (previewIndex.value <= 0 && hasMore.value && !await loadAll()) return
  if (!filteredImages.value.length) return
  previewId.value = previewIndex.value <= 0
    ? filteredImages.value[filteredImages.value.length - 1].id
    : filteredImages.value[previewIndex.value - 1].id
}

function selectTheaterImage(image) {
  previewId.value = image.id
  scheduleSlideshow()
}

function toggleSlideshow() {
  if (filteredImages.value.length < 2) return
  slideshowPlaying.value = !slideshowPlaying.value
}

function scheduleSlideshow() {
  window.clearTimeout(slideshowTimer)
  if (!lightboxVisible.value || !slideshowPlaying.value || filteredImages.value.length < 2) return
  slideshowTimer = window.setTimeout(theaterNext, slideshowInterval.value * 1000)
}

function onTheaterWheel(event) {
  if (theaterWheelLocked || Math.abs(event.deltaY) < 8) return
  theaterWheelLocked = true
  if (event.deltaY > 0) theaterNext()
  else theaterPrev()
  window.clearTimeout(theaterWheelTimer)
  theaterWheelTimer = window.setTimeout(() => { theaterWheelLocked = false }, 280)
}

function closePreview() {
  if (hasUnsavedChanges.value && !window.confirm('有尚未保存的修改，确定关闭详情吗？')) return
  previewId.value = null
}

function syncEditForm() {
  if (!previewImage.value) {
    editForm.title = ''
    editForm.description = ''
    editForm.folderId = ''
    hasUnsavedChanges.value = false
    return
  }
  editForm.title = previewImage.value.title
  editForm.description = previewImage.value.description || ''
  editForm.folderId = previewImage.value.folderId
  hasUnsavedChanges.value = false
}

function onFormChange() {
  hasUnsavedChanges.value = true
}

function ensureSelection() {
  if (previewId.value && !filteredImages.value.some(image => image.id === previewId.value)) previewId.value = null
}

function clearSelection() {
  selectedIds.value = []
}

function toggleImageSelection(image) {
  if (!selectionMode.value) toggleSelectionMode()
  if (selectionMode.value) handleImageClick(image)
}

function editSelectedImage() {
  const image = filteredImages.value.find(image => image.id === selectedIds.value[0])
  if (!image || selectedCount.value !== 1) return
  toggleSelectionMode()
  selectImage(image)
  nextTick(() => workspaceEl.value?.querySelector('.im-details-drawer input')?.focus())
}

function toggleSelectionMode() {
  if (!selectionMode.value && hasUnsavedChanges.value && !window.confirm('有尚未保存的修改，确定进入批量选择吗？')) return
  selectionMode.value = !selectionMode.value
  selectedIds.value = []
  if (selectionMode.value) previewId.value = null
}

async function selectAllVisible() {
  if (!await loadAll()) return
  selectedIds.value = filteredImages.value.map(image => image.id)
}

function openFolderDialog(folder, parentId = '') {
  folderDialog.visible = true
  folderDialog.targetId = folder?.id || null
  folderDialog.name = folder?.name || ''
  folderDialog.parentId = folder ? (folder.parentId || '') : (parentId || '')
  nextTick(() => folderInput.value?.focus())
}

async function saveFolder() {
  const name = folderDialog.name.trim()
  if (!name) return
  const parentId = folderDialog.parentId || null
  try {
    if (folderDialog.targetId) {
      await parseResponse(await fetch(`${API_BASE}/api/image/folders/${encodeURIComponent(folderDialog.targetId)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, parentId })
      }))
    } else {
      const data = await parseResponse(await fetch(`${API_BASE}/api/image/folders`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, parentId })
      }))
      if (data.folder?.id) selectFolder(data.folder.id)
    }
    folderDialog.visible = false
    await loadFolders()
  } catch (error) {
    loadError.value = detailOf(error, '保存目录失败')
  }
}

async function confirmDeleteFolder(folder) {
  const imageCount = folder.totalImageCount || folder.imageCount || 0
  const childCount = descendantIds(folder.id).length
  let message = `确定删除目录「${folder.name}」？`
  if (childCount || imageCount) {
    message = `删除「${folder.name}」会同时删除 ${childCount} 个子目录和 ${imageCount} 张图片，确定继续？`
  }
  if (!window.confirm(message)) return
  try {
    await parseResponse(await fetch(`${API_BASE}/api/image/folders/${encodeURIComponent(folder.id)}`, { method: 'DELETE' }))
    const removed = new Set([folder.id, ...descendantIds(folder.id)])
    if (removed.has(selectedFolderId.value)) selectFolder(ALL_FOLDER_ID)
    if (previewImage.value && removed.has(previewImage.value.folderId)) previewId.value = null
    await reload()
  } catch (error) {
    loadError.value = detailOf(error, '删除目录失败')
  }
}

function triggerUpload() {
  if (!folders.value.length) {
    openFolderDialog(null)
    return
  }
  if (!canDirectUpload.value) {
    uploadTargetDialog.folderId = folders.value[0]?.id || ''
    uploadTargetDialog.visible = true
    return
  }
  pendingUploadFolderId.value = selectedFolderId.value
  uploadInput.value?.click()
}

function confirmUploadTarget() {
  if (!uploadTargetDialog.folderId) return
  pendingUploadFolderId.value = uploadTargetDialog.folderId
  uploadTargetDialog.visible = false
  uploadInput.value?.click()
}

function onFilesSelected(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  const folderId = pendingUploadFolderId.value
  pendingUploadFolderId.value = ''
  uploadFiles(files, folderId)
}

async function uploadFiles(fileList, folderId = selectedFolderId.value) {
  const files = Array.from(fileList || []).filter(file => file.type.startsWith('image/'))
  if (!files.length || !folderId || folderId === ALL_FOLDER_ID || uploading.value) return
  uploading.value = true
  loadError.value = ''
  const form = new FormData()
  form.append('folderId', folderId)
  files.forEach(file => form.append('files', file))
  try {
    const data = await parseResponse(await fetch(`${API_BASE}/api/image/upload`, { method: 'POST', body: form }))
    await applyImageUpdates(data.uploaded || [])
    await loadFolders()
    const first = data.uploaded?.[0]
    if (first && images.value.some(image => image.id === first.id)) previewId.value = first.id
  } catch (error) {
    loadError.value = detailOf(error, '上传失败')
  } finally {
    uploading.value = false
  }
}

function onGalleryDragOver() {
  if (canDirectUpload.value) galleryDragOver.value = true
}

function onGalleryDragLeave() {
  galleryDragOver.value = false
}

function onGalleryDrop(event) {
  galleryDragOver.value = false
  if (canDirectUpload.value) uploadFiles(event.dataTransfer?.files || [], selectedFolderId.value)
}

function onPaste(event) {
  const files = Array.from(event.clipboardData?.files || [])
  if (canDirectUpload.value && files.some(file => file.type.startsWith('image/'))) uploadFiles(files, selectedFolderId.value)
}

function compareImages(a, b) {
  const compare = (left, right) => left < right ? -1 : left > right ? 1 : 0
  if (sortMode.value === 'name') return compare(a.title.toLowerCase(), b.title.toLowerCase()) || compare(a.id, b.id)
  if (sortMode.value === 'size') return b.fileSize - a.fileSize || compare(b.id, a.id)
  return compare(b.createdAt, a.createdAt) || compare(b.id, a.id)
}

async function applyImageUpdates(updates) {
  if (collection.value) {
    const changed = new Map(updates.map(image => [image.id, image]))
    images.value = images.value.map(image => changed.get(image.id) || image)
    return
  }
  const wasLoading = loading.value
  cancelImages()
  if (wasLoading) { await loadImages(); return }
  const query = searchQuery.value.trim().toLowerCase()
  const matches = image => (selectedFolderId.value === ALL_FOLDER_ID || image.folderId === selectedFolderId.value) &&
    (!query || `${image.title} ${image.originalName} ${image.description} ${folderPath(image.folderId)}`.toLowerCase().includes(query))
  const result = updateImagePrefix(images.value, updates, imageTotal.value, hasMore.value, matches, compareImages)
  images.value = result.images
  imageTotal.value = result.total
  hasMore.value = result.hasMore
  scheduleGrid()
}

function onFilmstripScroll() {
  filmstripStart.value = Math.floor((filmstripEl.value?.scrollLeft || 0) / 80)
  if (filmstripEl.value && filmstripEl.value.scrollLeft + filmstripEl.value.clientWidth + 200 >= filteredImages.value.length * 80 && hasMore.value && !loadingMore.value) loadImages(true)
}

async function saveImage() {
  if (!previewImage.value || saving.value) return
  saving.value = true
  try {
    const data = await parseResponse(await fetch(`${API_BASE}/api/image/${encodeURIComponent(previewImage.value.id)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: editForm.title,
        description: editForm.description,
        folderId: editForm.folderId
      })
    }))
    await applyImageUpdates([data.image])
    await loadFolders()
    if (data.image && images.value.some(image => image.id === data.image.id)) previewId.value = data.image.id
    hasUnsavedChanges.value = false
  } catch (error) {
    loadError.value = detailOf(error, '保存图片失败')
  } finally {
    saving.value = false
  }
}

let imageDeletePending = false

async function confirmDeleteImage(image) {
  if (!image || imageDeletePending) return
  imageDeletePending = true
  slideshowPlaying.value = false
  const deletingCurrent = previewId.value === image.id
  try {
    const accepted = await confirmDialog({
      title: '删除图片',
      message: `永久删除「${image.title}」。此操作不可撤销。`,
      confirmText: '删除',
      cancelText: '取消',
      tone: 'danger',
    })
    if (!accepted) return
    await parseResponse(await fetch(`${API_BASE}/api/image/${encodeURIComponent(image.id)}`, { method: 'DELETE' }))
    selectedIds.value = selectedIds.value.filter(id => id !== image.id)
    if (deletingCurrent) {
      const index = previewIndex.value
      const next = filteredImages.value[index + 1] || filteredImages.value[index - 1]
      previewId.value = next && next.id !== image.id ? next.id : null
      if (!previewId.value) closeTheater()
    }
    removeImages([image.id])
    refreshActivity()
    await loadFolders()
    scheduleGrid()
  } catch (error) {
    loadError.value = detailOf(error, '删除图片失败')
  } finally {
    imageDeletePending = false
  }
}

function openMoveDialog(ids) {
  if (!ids.length || !folders.value.length) return
  moveDialog.visible = true
  moveDialog.ids = [...ids]
  moveDialog.folderId = selectedFolderId.value === ALL_FOLDER_ID ? folders.value[0].id : selectedFolderId.value
}

async function saveMove() {
  try {
    const data = await parseResponse(await fetch(`${API_BASE}/api/image/batch-move`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ids: moveDialog.ids, folderId: moveDialog.folderId })
    }))
    moveDialog.visible = false
    selectedIds.value = []
    await applyImageUpdates(data.images || [])
    await loadFolders()
  } catch (error) {
    loadError.value = detailOf(error, '移动失败')
  }
}

async function confirmDeleteSelected() {
  if (!selectedIds.value.length || imageDeletePending) return
  imageDeletePending = true
  const ids = [...selectedIds.value]
  try {
    const accepted = await confirmDialog({
      title: '删除图片',
      message: `永久删除选中的 ${ids.length} 张图片。此操作不可撤销。`,
      confirmText: '删除',
      cancelText: '取消',
      tone: 'danger',
    })
    if (!accepted) return
    await parseResponse(await fetch(`${API_BASE}/api/image/batch-delete`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ids })
    }))
    if (ids.includes(previewId.value)) {
      previewId.value = null
      closeTheater()
    }
    removeImages(ids)
    refreshActivity()
    selectedIds.value = selectedIds.value.filter(id => !ids.includes(id))
    await loadFolders()
    scheduleGrid()
  } catch (error) {
    loadError.value = detailOf(error, '批量删除失败')
  } finally {
    imageDeletePending = false
  }
}

function previewPrev() {
  if (previewIndex.value > 0) previewId.value = filteredImages.value[previewIndex.value - 1].id
}

async function previewNext() {
  if (previewIndex.value >= filteredImages.value.length - 1 && hasMore.value && !await loadImages(true)) return
  if (previewIndex.value < filteredImages.value.length - 1) previewId.value = filteredImages.value[previewIndex.value + 1].id
}

function onKeyDown(event) {
  const tag = event.target?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || imageDeletePending) return
  if (lightboxVisible.value) {
    if (event.key === 'Escape') closeTheater()
    else if (event.key === 'ArrowLeft') theaterPrev()
    else if (event.key === 'ArrowRight') theaterNext()
    else if (event.code === 'Space') {
      event.preventDefault()
      toggleSlideshow()
    } else if (event.key === 'Delete') {
      event.preventDefault()
      confirmDeleteImage(previewImage.value)
    }
    return
  }
  if (event.key === 'Escape') {
    if (selectionMode.value) toggleSelectionMode()
    else if (previewImage.value) closePreview()
    return
  }
  if (!previewImage.value) return
  if (event.key === 'ArrowLeft') previewPrev()
  if (event.key === 'ArrowRight') previewNext()
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    saveImage()
  }
}

watch(selectedFolderId, () => { selectedIds.value = [] })
watch(filteredImages, ensureSelection)
watch(previewIndex, index => {
  if (index >= 0) page.value = Math.floor(index / pageSize.value) + 1
})
watch(previewImage, syncEditForm, { immediate: true })
watch(previewId, id => {
  if (id && previewImage.value) changeActivity('view', id)
})

// Keep the preview sequence stable while navigating or editing an image.
let refreshCollection = false
watch(() => activity.value.revision, revision => {
  if (!revision || !libraryReady || !collection.value) return
  const ids = activity.value[collection.value]
  if (!searchQuery.value && sortMode.value === 'recent' && ids.length === imageTotal.value &&
      images.value.every((image, index) => ids[index] === image.id)) return
  if (previewId.value || selectionMode.value) refreshCollection = true
  else loadImages()
})
watch([previewId, selectionMode, collection], () => {
  if (refreshCollection && !previewId.value && !selectionMode.value) {
    refreshCollection = false
    if (collection.value) loadImages()
  }
})
watch([lightboxVisible, slideshowPlaying, slideshowInterval, previewId], scheduleSlideshow)
watch([lightboxVisible, previewId], async () => {
  if (!lightboxVisible.value) return
  await nextTick()
  if (filmstripEl.value) {
    filmstripEl.value.scrollLeft = Math.max(0, previewIndex.value * 80 - filmstripEl.value.clientWidth / 2 + 36)
    onFilmstripScroll()
  }
})

onMounted(() => {
  reload()
  document.addEventListener('paste', onPaste)
  document.addEventListener('keydown', onKeyDown)
})

onUnmounted(() => {
  clearTimeout(imageSearchTimer)
  window.clearTimeout(slideshowTimer)
  window.clearTimeout(theaterWheelTimer)
  document.removeEventListener('paste', onPaste)
  document.removeEventListener('keydown', onKeyDown)
})
</script>

<style scoped>
.im-heart { position: absolute; top: 10px; right: 10px; z-index: 3; display: grid; place-items: center; width: 32px; height: 32px; border-radius: 50%; background: #ffffffed; color: var(--im-ink); }
.im-heart:hover, .im-heart[aria-pressed=true] { color: #ac3048; background: #fff5f5; }
.im-theater-head-actions button[aria-pressed=true] { color: #ff8597; }

.im-workspace { --im-ink: #202330; --im-muted: #686d7c; --im-line: #e6e7ed; --im-accent: #4f46e5; --im-active: #efedfc; display: flex; flex-direction: column; min-height: 560px; height: var(--visual-height, 100dvh); padding: 0 24px 24px; background: #f7f8fc; color: var(--im-ink); font-size: 14px; }
.im-workspace button { cursor: pointer; }
.im-workspace button:disabled { cursor: not-allowed; opacity: .4; }
.im-workspace :is(button, a, input, select, textarea):focus-visible { outline: 2px solid var(--im-accent); outline-offset: 3px; }
.im-topbar { display: flex; align-items: center; gap: 16px; padding: 22px 0; flex: none; }
.im-mobile-folders { display: none; }
.im-brand { display: flex; align-items: center; gap: 10px; font-size: 28px; font-weight: 750; white-space: nowrap; }
.im-brand span { padding: 2px 8px; border-radius: 6px; background: #eaeaf3; color: #5d6273; font-size: 13px; font-weight: 600; }
.im-search { display: flex; align-items: center; gap: 10px; width: min(540px, 100%); margin-left: auto; padding: 0 14px; height: 42px; background: white; min-width: 0; border: 1px solid var(--im-line); border-radius: 8px; color: var(--im-muted); }
.im-search input { width: 100%; min-width: 0; background: transparent; outline: none; font-size: 14px; color: var(--im-ink); }
.im-search:focus-within { border-color: var(--im-accent); background: #fff; }
.im-search svg { flex-shrink: 0; }
.im-upload-btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; height: 42px; font-weight: 600; padding: 0 16px; border: 1px solid var(--im-accent); border-radius: 7px; color: #fff; background: var(--im-accent, #4f46e5); font-size: 14px; white-space: nowrap; }
.im-upload-btn:hover { background: #4338ca; }
.im-root { position: relative; flex: 1; min-height: 0; gap: 18px; }
.im-panel { overflow: hidden; background: white; border: 1px solid var(--im-line); border-radius: 14px; box-shadow: 0 6px 22px #17193206; }
.im-root > aside { width: 218px; }
.im-sidebar-head { display: flex; align-items: center; justify-content: space-between; padding: 24px 18px 10px; font-size: 14px; font-weight: 600; }
.im-add-btn { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 5px; }
.im-add-btn:hover { background: var(--im-active); }
.im-folder-label { display: flex; justify-content: space-between; margin: 24px 12px 10px; color: var(--im-muted); font-size: 12px; }
.im-cat-item { display: flex; align-items: center; gap: 8px; width: 100%; padding: 10px; border-radius: 6px; text-align: left; }
.im-cat-item:hover { background: #f7f8fc; }
.im-cat-active, .im-cat-active:hover { background: var(--im-active); color: var(--im-accent); }
.im-cat-name { font-size: 14px; font-weight: 550; color: inherit; }
.im-cat-all-icon { color: var(--im-muted); flex-shrink: 0; }
.im-count-pill { font-size: 12px; color: var(--im-muted); }
.im-cat-active :is(.im-count-pill, .im-cat-all-icon) { color: inherit; }
.im-gallery-panel { position: relative; display: flex; }
.im-gallery-heading { padding: 24px 28px 10px; }
.im-heading-line > nav { margin-left: auto; }
.im-heading-line { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
.im-heading-line h2 { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 18px; font-weight: 650; }
.im-heading-line > span { color: var(--im-muted); font-size: 13px; white-space: nowrap; }
.im-breadcrumb { display: flex; align-items: center; gap: 6px; margin-top: 10px; color: var(--im-muted); font-size: 12px; flex-wrap: wrap; }
.im-breadcrumb button:hover { color: var(--im-accent); text-decoration: underline; }
.im-gallery-toolbar { display: flex; align-items: center; flex-wrap: wrap; justify-content: space-between; gap: 12px; padding: 10px 28px 20px; }
.im-folder-tabs { display: flex; gap: 4px; overflow-x: auto; max-width: 100%; min-width: 0; scrollbar-width: thin; }
.im-folder-tabs button { flex-shrink: 0; padding: 7px 14px; border-radius: 6px; font-size: 14px; }
.im-folder-tabs button:hover { background: var(--im-active); }
.im-folder-tabs button.is-active { background: var(--im-active); color: #4338ca; font-weight: 600; }
.im-toolbar-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.im-view-control, .im-select-mode-btn, .im-theater-trigger { display: inline-flex; align-items: center; justify-content: center; gap: 7px; height: 34px; padding: 0 10px; border: 1px solid var(--im-line); border-radius: 6px; background: transparent; color: #5d6273; font-size: 13px; white-space: nowrap; }
.im-view-control select { background: transparent; color: inherit; outline: none; max-width: 104px; }
.im-select-mode-btn:hover, .im-select-mode-btn.is-active, .im-theater-trigger:hover { background: var(--im-active); border-color: #a5b4fc; color: #4338ca; }
.im-theater-trigger svg { width: 16px; height: 16px; }
.im-gallery-scroll { padding: 0 28px 24px; overflow-anchor: none; }
.im-gallery-scroll.has-selection { padding-bottom: 105px; }
.im-image-grid { position: relative; overflow-anchor: none; }
.im-card { cursor: pointer; border-radius: 7px; }
.im-card-thumb { position: relative; width: 100%; aspect-ratio: var(--thumb-ratio, 1.33333); border-radius: 7px; overflow: hidden; background: #eef0f5; }
.im-card-thumb img { width: 100%; height: 100%; object-fit: cover; }
.im-photo-hit { position: absolute; inset: 0; z-index: 1; border-radius: inherit; }
.im-card-active .im-card-thumb, .im-card-selected .im-card-thumb { outline: 2px solid var(--im-accent); outline-offset: -2px; }
.im-card-selected .im-card-thumb::after { content: ''; position: absolute; inset: 0; pointer-events: none; border: 3px solid var(--im-accent); border-radius: inherit; z-index: 1; }
.im-card-body { box-sizing: border-box; height: 54px; padding: 8px 1px 0; }
.im-card-title { font-size: 14px; font-weight: 600; color: var(--im-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.im-card-meta { display: flex; justify-content: space-between; gap: 8px; margin-top: 3px; font-size: 12px; color: var(--im-muted); }
.im-card-meta span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.im-check { position: absolute; top: 10px; left: 10px; z-index: 3; display: grid; place-items: center; width: 28px; height: 28px; border-radius: 6px; background: #ffffffed; opacity: 0; cursor: pointer; transition: opacity .15s; }
.im-check input { width: 16px; height: 16px; accent-color: var(--im-accent); cursor: pointer; }
.im-check.is-visible, .im-card:hover .im-check, .im-card:focus-within .im-check { opacity: 1; }
.im-quick-view { position: absolute; right: 10px; bottom: 10px; z-index: 3; display: grid; place-items: center; width: 32px; height: 32px; border-radius: 6px; color: white; background: #171932b8; opacity: 0; }
.im-quick-view svg { width: 16px; height: 16px; }
.im-card:hover .im-quick-view, .im-card:focus-within .im-quick-view { opacity: 1; }
.im-selection-bar { position: absolute; bottom: 52px; left: 50%; transform: translateX(-50%); z-index: 10; display: flex; align-items: center; justify-content: center; gap: 4px; width: max-content; max-width: calc(100% - 32px); flex-wrap: wrap; padding: 10px 12px; border: 1px solid var(--im-line); border-radius: 12px; background: #fffffff5; box-shadow: 0 8px 28px #17193224; font-size: 13px; backdrop-filter: blur(12px); }
.im-selection-bar > span { padding: 0 12px 0 2px; margin-right: 4px; border-right: 1px solid var(--im-line); white-space: nowrap; }
.im-selection-bar strong { color: var(--im-accent); }
.im-selection-bar button { display: inline-flex; align-items: center; gap: 6px; padding: 7px 9px; border-radius: 5px; white-space: nowrap; }
.im-selection-bar button:hover:not(:disabled) { background: var(--im-active); }
.im-selection-bar .danger { color: #a54435; }
.im-gallery-footer { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 36px; padding: 8px 28px; border-top: 1px solid var(--im-line); color: var(--im-muted); font-size: 12px; }
.im-empty { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 220px; padding: 32px 16px; text-align: center; color: var(--im-muted); }
.im-empty svg { width: 40px; height: 40px; margin-bottom: 14px; opacity: .55; }
.im-empty p { font-size: 16px; color: var(--im-ink); }
.im-empty span { font-size: 13px; margin-top: 8px; }
.im-empty-compact { min-height: 150px; }
.im-notice { display: flex; justify-content: space-between; gap: 12px; padding: 12px 24px; background: #faf0db; color: #83522c; font-size: 14px; }
.im-subfolder-row { display: inline-flex; align-items: center; gap: 10px; width: 190px; max-width: 100%; padding: 10px 12px; margin: 0 10px 16px 0; border: 1px solid var(--im-line); border-radius: 7px; background: #f7f8fc; vertical-align: top; }
.im-subfolder-row:hover { border-color: #a5b4fc; }
.im-subfolder-icon { color: var(--im-accent); }
.im-subfolder-icon svg { width: 23px; height: 23px; }
.im-details-drawer { width: 350px; flex: 0 0 350px; border-left: 1px solid var(--im-line); background: #fff; }
.im-panel-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; padding: 18px 16px; border-bottom: 1px solid var(--im-line); }
.im-panel-title { font-size: 15px; font-weight: 600; }
.im-panel-sub { color: var(--im-muted); font-size: 12px; margin-top: 5px; }
.im-icon-chip { display: none; }
.im-crumb-sep { margin: 0 4px; }
.im-tool-btn, .im-save-btn, .im-mini-btn { padding: 6px 10px; border: 1px solid var(--im-line); border-radius: 6px; color: #5d6273; background: #f7f8fc; font-size: 13px; }
.im-save-btn { background: var(--im-accent, #4f46e5); color: white; border-color: var(--im-accent); }
.im-close-btn { font-size: 18px; line-height: 1; }
.im-preview-stage { position: relative; min-height: 200px; border-radius: 8px; overflow: hidden; background: #eef0f5; display: grid; place-items: center; }
.im-preview-stage img { max-width: 100%; max-height: 45vh; object-fit: contain; }
.im-expand-btn { position: absolute; top: 10px; right: 10px; width: 32px; height: 32px; border-radius: 6px; color: white; background: #171932b8; display: grid; place-items: center; }
.im-expand-btn svg { width: 16px; height: 16px; }
.im-meta-box { padding: 10px 12px; background: #f7f8fc; border-radius: 6px; }
.im-meta-row { display: flex; justify-content: space-between; gap: 12px; padding: 5px 0; font-size: 12px; color: var(--im-muted); }
.im-meta-row strong { font-weight: 500; color: var(--im-ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.im-unsaved { color: #9a642e; font-size: 13px; }
.im-danger-text { color: #a54435; }
.im-drop-overlay { position: absolute; inset: 8px; z-index: 5; display: grid; place-items: center; border: 2px dashed var(--im-accent); border-radius: 12px; background: #efedfced; color: var(--im-accent); font-weight: 600; pointer-events: none; }
.im-load-more { display: block; margin: 20px auto; }
.im-theater { position: fixed; inset: 0; z-index: 70; overflow: hidden; color: #fff; background: radial-gradient(circle at 50% 30%, #172033 0%, #070b13 58%, #02040a 100%); }
.im-theater-head { position: absolute; inset: 0 0 auto; z-index: 5; display: flex; align-items: center; justify-content: space-between; gap: 20px; min-height: 62px; padding: 12px 22px; border-bottom: 1px solid rgba(255,255,255,.08); background: rgba(2,6,23,.72); backdrop-filter: blur(18px); }
.im-theater-head p { font-size: 15px; font-weight: 700; }
.im-theater-head span { display: block; margin-top: 2px; color: rgba(255,255,255,.48); font-size: 11px; }
.im-theater-head-actions { display: flex; align-items: center; gap: 8px; }
.im-theater-head-actions a, .im-theater-head-actions button { display: grid; place-items: center; min-width: 34px; height: 34px; padding: 0 10px; border: 1px solid rgba(255,255,255,.12); border-radius: 10px; color: rgba(255,255,255,.82); background: rgba(255,255,255,.07); font-size: 12px; }
.im-theater-head-actions button { padding: 0; font-size: 21px; }
.im-theater-head-actions button.im-theater-text { padding: 0 10px; font-size: 12px; color: #fecaca; }
.im-theater-stage { position: absolute; inset: 62px 0 118px; z-index: 1; overflow: hidden; }
.im-theater-image-wrap { position: absolute; inset: 12px 72px; z-index: 1; overflow: hidden; }
.im-theater-image { position: absolute; inset: 0; z-index: 2; display: block; width: auto; height: auto; max-width: 100%; max-height: 100%; margin: auto; object-fit: contain; border-radius: 8px; filter: drop-shadow(0 24px 42px rgba(0,0,0,.42)); user-select: none; animation: im-image-in .22s ease both; }
.im-theater-nav { position: absolute; top: 50%; z-index: 2; transform: translateY(-50%); width: 46px; height: 62px; border: 1px solid rgba(255,255,255,.1); border-radius: 14px; color: #fff; background: rgba(15,23,42,.58); font-size: 34px; line-height: 1; backdrop-filter: blur(10px); transition: background .18s ease, transform .18s ease; }
.im-theater-nav:hover { transform: translateY(-50%) scale(1.04); background: rgba(79,70,229,.72); }
.im-theater-nav.left { left: 18px; }
.im-theater-nav.right { right: 18px; }
.im-theater-footer { position: absolute; inset: auto 0 0; z-index: 5; min-height: 118px; padding: 10px 18px 12px; border-top: 1px solid rgba(255,255,255,.08); background: rgba(2,6,23,.78); backdrop-filter: blur(18px); }
.im-slideshow-controls { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }
.im-play-button { display: inline-flex; align-items: center; gap: 7px; height: 34px; padding: 0 13px; border-radius: 10px; color: #fff; background: #4f46e5; font-size: 12px; font-weight: 800; }
.im-play-button.is-playing { background: #0f766e; }
.im-play-button svg { width: 15px; height: 15px; }
.im-slideshow-controls label { display: inline-flex; align-items: center; gap: 6px; color: rgba(255,255,255,.55); font-size: 11px; }
.im-slideshow-controls select { padding: 5px 8px; border: 1px solid rgba(255,255,255,.12); border-radius: 8px; color: #fff; background: #172033; outline: none; }
.im-theater-hint { margin-left: auto; color: rgba(255,255,255,.38); font-size: 10px; }
.im-slideshow-progress { height: 2px; margin-bottom: 8px; overflow: hidden; border-radius: 999px; background: rgba(255,255,255,.08); }
.im-slideshow-progress span { display: block; width: 100%; height: 100%; transform-origin: left; background: linear-gradient(90deg, #6366f1, #22d3ee); animation: im-progress var(--slide-duration) linear forwards; }
.im-filmstrip { overflow-anchor: none; display: flex; gap: 8px; overflow-x: auto; padding: 2px 1px 4px; scroll-behavior: smooth; }
.im-filmstrip button { width: 72px; height: 50px; flex: 0 0 72px; overflow: hidden; border: 2px solid transparent; border-radius: 9px; opacity: .5; transition: opacity .18s ease, border-color .18s ease, transform .18s ease; }
.im-filmstrip button:hover { opacity: .85; }
.im-filmstrip button.is-active { transform: translateY(-1px); border-color: #818cf8; opacity: 1; }
.im-filmstrip img { width: 100%; height: 100%; object-fit: cover; }
@keyframes im-progress { from { transform: scaleX(0); } to { transform: scaleX(1); } }
@keyframes im-image-in { from { opacity: 0; transform: translateX(14px) scale(.988); } to { opacity: 1; transform: none; } }
.im-danger-solid { background: #e11d48 !important; }
.im-modal-mask { position: fixed; inset: 0; z-index: 60; display: flex; align-items: center; justify-content: center; background: rgba(15,23,42,.4); backdrop-filter: blur(6px); }
.im-modal { width: 380px; padding: 24px; border-radius: 18px; background: #fff; box-shadow: 0 25px 60px -15px rgba(0,0,0,.3); }
.im-modal-lg { width: 480px; }
.im-modal h3 { margin-bottom: 16px; font-size: 17px; font-weight: 700; color: #1f2937; }
.im-field-label { display: block; margin-bottom: 6px; color: #6b7280; font-size: 12px; font-weight: 600; }
.im-input { width: 100%; padding: 9px 12px; border: 1px solid #e5e7eb; border-radius: 11px; font-size: 13.5px; outline: none; }
.im-input:focus { border-color: #14b8a6; box-shadow: 0 0 0 3px rgba(20,184,166,.12); }
.im-modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 20px; }
.im-btn-ghost { padding: 8px 16px; color: #6b7280; border-radius: 10px; }
.im-btn-primary { padding: 8px 18px; color: #fff; border-radius: 10px; background: linear-gradient(135deg, #0d9488, #6366f1); font-weight: 700; }
.im-scroll { scrollbar-width: thin; scrollbar-color: #cbd5e1 transparent; }

.im-btn-primary { background: var(--im-accent, #4f46e5); }
.im-input { border-color: var(--im-line); border-radius: 7px; background: #fff; font-size: 14px; }
.im-input:focus { border-color: var(--im-accent); box-shadow: 0 0 0 3px #4f46e514; }
.im-field-label { color: var(--im-muted); font-size: 14px; }
.im-modal { max-width: calc(100vw - 32px); background: #fff; border-radius: 12px; }
.im-scroll { scrollbar-color: #c7cad8 transparent; }
.im-play-button { background: var(--im-accent, #4f46e5); }
.im-filmstrip button.is-active { border-color: #a5b4fc; }
.im-slideshow-progress span { background: #a5b4fc; }
.im-theater-nav:hover { background: #4f46e5cc; }
@media (max-width: 1400px) {
  .im-details-drawer { position: absolute; top: 0; right: 0; bottom: 0; z-index: 12; box-shadow: -12px 0 40px #17193218; }
}
@media (max-width: 900px) {
  .im-workspace { padding: 0 12px 12px; height: max(560px, calc(var(--visual-height, 100dvh) - 64px)); }
  .im-root > aside { width: 180px; }
  .im-topbar { padding: 14px 0; gap: 12px; }
  .im-gallery-heading { padding: 24px 18px 10px; }
  .im-gallery-toolbar { padding: 10px 18px 16px; }
  .im-gallery-scroll { padding-left: 18px; padding-right: 18px; }
}
@media (max-width: 640px) {
  .im-topbar { flex-wrap: wrap; gap: 12px; }
  .im-mobile-folders { display: grid; place-items: center; width: 30px; height: 34px; border: 1px solid var(--im-line); border-radius: 5px; }
  .im-brand { margin-right: auto; font-size: 22px; }
  .im-upload-btn { padding-inline: 10px; }
  .im-search { order: 3; width: 100%; }
  .im-root { flex-direction: column; gap: 10px; }
  .im-root > aside { display: none; width: 100%; max-height: 160px; }
  .im-root > aside.is-open { display: flex; }
  .im-sidebar-head { padding: 8px 16px 0; }
  .im-folder-label { margin: 8px 12px; }
  .im-heading-line { gap: 12px; }
  .im-gallery-heading { padding-top: 16px; }
  .im-gallery-toolbar { gap: 8px; }
  .im-toolbar-actions { gap: 5px; }
  .im-view-control, .im-select-mode-btn, .im-theater-trigger { padding: 0 8px; }
  .im-gallery-footer { padding: 8px 16px; }
  .im-gallery-footer span:last-child { display: none; }
  .im-details-drawer { position: fixed; inset: 10px; width: auto; border-radius: 12px; z-index: 40; }
  .im-selection-bar { bottom: 44px; gap: 2px; padding: 8px; }
  .im-selection-bar button { padding: 6px; }
  .im-gallery-scroll.has-selection { padding-bottom: 145px; }
  .im-theater-image-wrap { inset: 8px 48px; }
  .im-theater-nav { width: 38px; height: 52px; }
  .im-theater-nav.left { left: 7px; }
  .im-theater-nav.right { right: 7px; }
  .im-theater-hint { display: none; }
}
@media (hover: none) { .im-check, .im-quick-view { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .im-theater-image { animation: none; } .im-filmstrip { scroll-behavior: auto; } }
</style>
