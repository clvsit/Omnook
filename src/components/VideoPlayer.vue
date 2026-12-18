<template>
  <section ref="workspaceEl" class="video-workspace" :class="{ 'video-workspace--browse': !currentVideo }" aria-labelledby="video-page-title">
    <header class="video-page-header">
      <div class="video-page-heading">
        <h1 id="video-page-title">
          <button v-if="currentVideo" type="button" class="favorite-button" @click="returnToLibrary">← 返回列表</button>
          {{ currentVideo ? '视频播放' : '视频列表' }}
        </h1>
        
      </div>
      <div class="video-page-actions">
        <div class="library-summary" aria-label="媒体库统计">
          <span v-for="stat in headerStats.slice(0, 2)" :key="stat.label"><strong>{{ stat.value }}</strong>{{ stat.label }}</span>
        </div>
        <button type="button" class="video-primary-button" :disabled="quizFlowState === 'processing' || !localVideoItems.length" @click="playRandomAndPrepareQuiz">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" :class="{ 'animate-spin': quizFlowState === 'processing' }"><path stroke-linecap="round" stroke-linejoin="round" d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5" /></svg>
          {{ quizFlowState === 'processing' ? '正在截取片段…' : '随机播放并截片' }}
        </button>
      </div>
    </header>

    <div v-if="viewingError" class="video-error" role="alert">
      <span>{{ viewingError }}</span>
      <button type="button" @click="refreshViewing()">重试</button>
    </div>
    <div v-if="loadError" class="video-error" role="alert">
      <span>{{ loadError }}</span>
      <button type="button" @click="loadVideos">重试</button>
      <button type="button" aria-label="关闭错误提示" @click="loadError = ''">关闭</button>
    </div>

    <div class="watch-layout" :class="{ 'watch-layout--browse': !currentVideo, 'watch-layout--theater': currentVideo && playerSize === 'theater', 'watch-layout--portrait': currentVideo && currentOrientation === 'portrait' }">
      <div v-if="currentVideo" class="watch-main">
        <div class="player-frame">
          <div class="player-topline">
            <span class="player-status"><i :class="{ 'is-playing': isPlaying }"></i>{{ isPlaying ? '正在播放' : currentVideo ? '已暂停' : '准备就绪' }}</span>
            <span v-if="currentVideo" class="player-format">{{ resolutionLabel }}<span>·</span>{{ currentOrientationLabel }}</span>
            <span v-else class="player-format">本地与网络视频</span>
          </div>
          <div class="video-stage">
            <div class="video-viewport" :class="playerViewportClass" :style="playerViewportStyle">
              <video ref="videoPlayer" :key="currentVideo" :src="getVideoPath(currentVideo)" class="video-element" controls playsinline preload="metadata" :aria-label="getVideoTitle(currentVideo)"
                @loadedmetadata="onLoadedMetadata" @play="onPlay" @pause="onPause" @ended="onEnded" @timeupdate="onTimeUpdate" @volumechange="syncVolume" @error="onVideoError"></video>
            </div>
          </div>
          <div class="player-toolbar">
            <div class="transport">
              <button v-for="step in [-1, 1]" :key="step" class="player-tool" :aria-label="step < 0 ? '上一部视频' : '下一部视频'" :title="adjacent(step) ? getVideoTitle(adjacent(step)) : ''" :disabled="!adjacent(step)" @click="selectVideo(adjacent(step), { fromQueue: true })">
                <svg viewBox="0 0 24 24" fill="currentColor" :style="{transform: step < 0 ? 'rotate(180deg)' : ''}"><path d="M5 4v16l12-8zM17 4h2v16h-2z"/></svg>
              </button>
            </div>
            <label class="autoplay-control"><input v-model="autoPlayNext" type="checkbox" role="switch" /><span>连续播放</span></label>
            <div class="player-toolbar-actions">
              <label class="speed-control"><span>倍速</span><select v-model.number="playbackRate" aria-label="播放速度" :disabled="!currentVideo" @change="setPlaybackRate"><option v-for="rate in playbackRates" :key="rate" :value="rate">{{ rate }}×</option></select></label>
              <span class="toolbar-divider"></span>
              <button type="button" class="player-tool" :disabled="!currentVideo || !canPictureInPicture" aria-label="画中画" title="画中画" @click="togglePictureInPicture"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="2" /><rect x="12" y="11" width="6" height="5" rx="1" /></svg></button>
              <button type="button" class="player-tool" :disabled="!currentVideo" aria-label="全屏播放" title="全屏播放" @click="enterFullscreen"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M8 3H3v5m13-5h5v5M8 21H3v-5m13 5h5v-5" /></svg></button>
            </div>
          </div>
        </div>

        <div class="watch-details" :class="{ 'before-play': !currentVideo }">
          <div class="watch-title-row">
            <div class="watch-title-copy"><h2>{{ currentVideo ? getVideoTitle(currentVideo) : '播放设置' }}</h2>
              <p v-if="currentVideo" class="watch-metadata"><span>{{ getVideoPlayCount(currentVideo) }} 次播放</span><span>时长 {{ formatTime(duration) }}</span><span>已观看 {{ Math.round(savedProgress) }}%</span><span v-if="getVideoDance(currentVideo)">舞蹈 {{ getVideoDance(currentVideo) }}</span><span v-if="getVideoCastLabel(currentVideo)">{{ getVideoCastLabel(currentVideo) }}</span></p>
            </div>
            <div v-if="currentVideo" class="watch-title-actions">
              <button type="button" class="favorite-button" :disabled="!currentVideo" aria-label="编辑视频资料" @click="openVideoDetails(currentVideo)">编辑</button>
              <button v-if="currentVideo && !isNetworkVideo(currentVideo)" type="button" class="favorite-button is-danger" aria-label="删除当前视频" @click="removeLocalVideo(currentVideo)">删除</button>
              <button type="button" class="favorite-button" :class="{ 'is-active': isFavorite(currentVideo) }" :disabled="!currentVideo" :aria-pressed="isFavorite(currentVideo)" @click="toggleFavorite(currentVideo)"><svg viewBox="0 0 24 24" :fill="isFavorite(currentVideo) ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.7"><path stroke-linecap="round" stroke-linejoin="round" d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9L12 3Z" /></svg>{{ isFavorite(currentVideo) ? '已收藏' : '收藏' }}</button>
            </div>
          </div>
          <div class="watch-options">
            <div class="watch-creator"><span class="creator-avatar">{{ currentVideoAuthor ? currentVideoAuthor.slice(0, 1) : '影' }}</span><div><strong>{{ currentVideoAuthor || '我的媒体库' }}</strong><span>{{ currentVideo ? formatWatchDuration(getVideoInfo(currentVideo)?.watchDuration) + ' 累计观看' : '选择适合屏幕的播放尺寸' }}</span></div></div>
            <div class="player-sizes" role="group" aria-label="播放器尺寸"><button v-for="option in playerSizeOptions" :key="option.value" type="button" :class="{ 'is-active': playerSize === option.value }" :title="option.description" :aria-pressed="playerSize === option.value" @click="setPlayerSize(option.value)">{{ option.label }}</button></div>
          </div>
        </div>

        <!-- Existing quiz processing, ready and error states remain below the player. -->
                  <div
            v-if="quizFlowState !== 'idle'"
            class="mt-4 flex flex-col gap-3 rounded-2xl border p-4 sm:flex-row sm:items-center sm:justify-between"
            :class="quizFlowPanelClass"
          >
            <div class="flex min-w-0 items-start gap-3">
              <span class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white/80 shadow-sm">
                <span v-if="quizFlowState === 'processing'" class="loading loading-spinner loading-sm text-violet-600"></span>
                <svg v-else-if="quizFlowState === 'ready' || quizFlowState === 'clips_ready'" class="h-5 w-5 text-emerald-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m5 12 4 4L19 6" /></svg>
                <svg v-else class="h-5 w-5 text-amber-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v4m0 4h.01M10.3 3.7 2.6 17a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.7a2 2 0 0 0-3.4 0Z" /></svg>
              </span>
              <div class="min-w-0">
                <p class="font-bold text-slate-800">{{ quizFlowTitle }}</p>
                <p class="mt-1 text-sm leading-5 text-slate-500">{{ quizFlowDetail }}</p>
                <p v-if="quizVideoName" class="mt-1 truncate text-sm text-slate-400" :title="quizVideoName">对应视频：{{ getVideoTitle(quizVideoName) }}</p>
              </div>
            </div>
            <button v-if="quizFlowState === 'ready'" type="button" class="shrink-0 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-emerald-700" @click="openPreparedQuiz">查看已有问答</button>
            <button v-else-if="quizFlowState === 'clips_ready' || quizFlowState === 'error'" type="button" class="shrink-0 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-600 transition hover:border-violet-300 hover:text-violet-600" @click="dismissQuizFlow">完成</button>
          </div>
      </div>

      <aside class="watch-library" aria-labelledby="library-title">
        <div class="library-header">
          <div class="library-title-row"><h2 id="library-title">媒体库<span>{{ videos.length }}</span></h2><div class="library-tools">
            <template v-if="!currentVideo">
              <button type="button" class="library-action" :class="{ 'is-active': preferGrid }" :aria-pressed="preferGrid" aria-label="网格展示" title="网格展示" @click="preferGrid = true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/></svg>
              </button>
              <button type="button" class="library-action" :class="{ 'is-active': !preferGrid }" :aria-pressed="!preferGrid" aria-label="列表展示" title="列表展示" @click="preferGrid = false">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 5h3m3 0h12M3 12h3m3 0h12M3 19h3m3 0h12"/></svg>
              </button>
            </template>
            <button v-if="currentVideo" type="button" class="library-action tooltip tooltip-bottom" data-tip="定位当前视频" aria-label="定位当前视频" @click="locateCurrentVideo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="6"/><path stroke-linecap="round" d="M12 3v3m0 12v3M3 12h3m12 0h3"/></svg></button>
            <button type="button" class="library-action library-upload tooltip tooltip-bottom" data-tip="上传视频" aria-label="上传视频" :disabled="isScanning || uploadActive" @click="openVideoUpload"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M12 16V5m0 0 4 4m-4-4L8 9" /><path stroke-linecap="round" stroke-linejoin="round" d="M5 16.5V18a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-1.5" /></svg></button>
            <button type="button" class="library-action tooltip tooltip-bottom" :class="{ 'is-active': showNetworkForm }" data-tip="添加网络视频" aria-label="添加网络视频" :aria-expanded="showNetworkForm" aria-controls="network-video-form" @click="showNetworkForm = !showNetworkForm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M10 13a5 5 0 0 0 7.1.1l2-2a5 5 0 0 0-7.1-7.1l-1.1 1.1M14 11a5 5 0 0 0-7.1-.1l-2 2A5 5 0 0 0 12 20l1.1-1.1" /></svg></button>
            <button type="button" class="library-action tooltip tooltip-bottom" :disabled="!filteredVideos.length" data-tip="随机播放" aria-label="随机播放" @click="playRandom"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5" /></svg></button>
            <button type="button" class="library-action tooltip tooltip-bottom" :disabled="isScanning || uploadActive" data-tip="扫描媒体目录" aria-label="扫描媒体目录" @click="handleScanAndUpdate"><svg :class="{ 'animate-spin': isScanning }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6" /></svg></button>
          </div></div>
          <dialog id="video-upload-dialog" ref="uploadDialog" class="modal" @close="uploadFormError = ''">
            <form class="modal-box upload-dialog" @submit.prevent="submitUploadDialog">
              <div class="upload-dialog-head">
                <h3>上传视频</h3>
                <p v-if="uploadQueue.length" class="upload-dialog-step">第 {{ uploadIndex + 1 }} 部，共 {{ uploadQueue.length }} 部</p>
              </div>
              <p class="upload-dialog-note">一次最多 10 个。每部单独改标题，作者、舞蹈和人数会带到下一部。</p>
              <button type="button" class="upload-file-pick" :class="{ 'is-chosen': uploadForm.file }" @click="uploadInput?.click()">
                <span class="upload-file-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M12 16V5m0 0 4 4m-4-4L8 9" /><path stroke-linecap="round" stroke-linejoin="round" d="M5 16.5V18a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-1.5" /></svg></span>
                <span class="upload-file-copy"><strong>{{ uploadForm.file?.name || '选择视频文件' }}</strong><span>{{ uploadForm.file ? '点击更换' : '未选择文件' }}</span></span>
              </button>
              <input id="video-upload-file" ref="uploadInput" class="library-upload-input" type="file" multiple accept=".mp4,.mov,.avi,.wmv,.flv,.mkv,.webm,video/*" @change="onUploadFilePicked" />
              <div class="upload-fields">
                <label class="upload-field-wide">标题<input v-model="uploadForm.title" aria-label="视频标题" maxlength="120" placeholder="可修改，不填则从文件名识别" /></label>
                <label class="upload-field-wide">作者<input v-model="uploadForm.author" aria-label="视频作者" maxlength="80" placeholder="可选，不填则从文件名识别" /></label>
                <label>舞蹈<input v-model="uploadForm.dance" aria-label="舞蹈" maxlength="80" placeholder="可选" /></label>
                <label>人数<select v-model="uploadForm.cast" aria-label="单人或多人"><option value="">不填写</option><option value="single">单人</option><option value="group">多人</option></select></label>
              </div>
              <p v-if="uploadFormError" class="upload-dialog-error">{{ uploadFormError }}</p>
              <div class="upload-dialog-actions">
                <button type="button" aria-label="取消上传" @click="uploadDialog?.close()">取消</button>
                <button v-if="uploadIndex > 0" type="button" aria-label="上一部" @click="showUploadItem(uploadIndex - 1)">上一部</button>
                <button type="submit" :disabled="uploadActive" :aria-label="uploadIndex < uploadQueue.length - 1 ? '下一部' : '开始上传'">{{ uploadIndex < uploadQueue.length - 1 ? '下一部' : '开始上传' }}</button>
              </div>
            </form>
            <form method="dialog" class="modal-backdrop"><button aria-label="关闭上传">关闭</button></form>
          </dialog>
          <dialog id="video-detail-dialog" ref="detailDialog" class="modal" @close="detailError = ''">
            <form class="modal-box upload-dialog" @submit.prevent="submitVideoDetails">
              <h3>编辑视频资料</h3>
              <p>{{ detailForm.network ? '只改显示信息，播放地址和播放进度保持不变。' : '只改显示信息，文件名和播放进度保持不变。' }}</p>
              <p v-if="!detailForm.network && detailForm.fileName" class="upload-dialog-file">{{ detailForm.fileName }}</p>
              <div class="upload-fields">
                <label class="upload-field-wide">标题<input v-model="detailForm.title" aria-label="视频标题" maxlength="120" :placeholder="detailForm.network ? '标题' : '不填则从文件名识别'" /></label>
                <label class="upload-field-wide">作者<input v-model="detailForm.author" aria-label="视频作者" maxlength="80" :placeholder="detailForm.network ? '作者' : '不填则从文件名识别'" /></label>
                <label class="upload-field-wide">视频分类<select v-model="detailForm.category" :disabled="!detailForm.revision">
                  <option value="none">未分类</option>
                  <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
                </select></label>
                <label>舞蹈<input v-model="detailForm.dance" aria-label="舞蹈" maxlength="80" placeholder="可选" /></label>
                <label>人数<select v-model="detailForm.cast" aria-label="单人或多人"><option value="">不填写</option><option value="single">单人</option><option value="group">多人</option></select></label>
              </div>
              <p v-if="detailError" class="upload-dialog-error">{{ detailError }}</p>
              <div class="upload-dialog-actions">
                <button type="button" aria-label="取消编辑" @click="detailDialog?.close()">取消</button>
                <button type="submit" :disabled="detailSaving">保存</button>
              </div>
            </form>
            <form method="dialog" class="modal-backdrop"><button aria-label="关闭编辑">关闭</button></form>
          </dialog>
                    <form id="network-video-form" v-if="showNetworkForm" class="mt-4 rounded-2xl border border-indigo-100 bg-indigo-50/60 p-3" @submit.prevent="addNetworkVideo">
            <div class="flex items-center justify-between gap-2">
              <strong class="text-sm text-indigo-900">添加网络视频直链</strong>
              <button type="button" class="text-sm font-semibold text-slate-400" @click="showNetworkForm = false">收起</button>
            </div>
            <input v-model.trim="networkForm.url" type="url" aria-label="网络视频直链" required class="network-input mt-2" placeholder="https://example.com/video.mp4" />
            <div class="mt-2 grid grid-cols-2 gap-2">
              <input v-model.trim="networkForm.title" aria-label="网络视频标题" class="network-input" placeholder="标题（可选）" />
              <input v-model.trim="networkForm.author" aria-label="网络视频作者" class="network-input" placeholder="作者（可选）" />
            </div>
            <p v-if="networkFormError" class="mt-2 text-sm leading-4 text-rose-600">{{ networkFormError }}</p>
            <p v-else class="mt-2 text-sm leading-4 text-slate-400">请填写 MP4、WebM、MOV 等视频文件地址；普通网页地址不能直接播放。</p>
            <button type="submit" class="mt-2 w-full rounded-xl bg-indigo-600 px-3 py-2 text-sm font-bold text-white transition hover:bg-indigo-700">添加并播放</button>

            <div v-if="networkVideos.length" class="mt-3 border-t border-indigo-100 pt-2">
              <div v-for="item in networkVideos" :key="item.fileName" class="flex items-center gap-2 py-1.5 text-sm">
                <span class="min-w-0 flex-1 truncate text-slate-600" :title="item.url">{{ item.title }}</span>
                <button type="button" class="shrink-0 font-semibold text-rose-500" @click="removeNetworkVideo(item.fileName)">删除</button>
              </div>
            </div>
          </form>
          <div v-if="uploadEntries.length" class="library-upload-panel" aria-live="polite">
            <div v-for="(entry, index) in uploadEntries" :key="`${entry.name}-${index}`" class="library-upload-row">
              <p class="library-upload-name">{{ entry.video?.title || entry.name }}</p>
              <p v-if="entry.phase === 'probing'">正在读取媒体信息…</p>
              <p v-else-if="entry.phase === 'uploading' || entry.phase === 'queued'">{{ Math.round((entry.percent || 0) * 100) }}%</p>
              <p v-if="entry.error" class="library-upload-error">{{ entry.error }}</p>
              <p v-if="entry.warnings?.length">{{ entry.warnings.join(' ') }}</p>
              <p v-if="entry.hiddenByFilter">已加入，但当前筛选未显示</p>
              <button v-if="entry.video" type="button" @click="selectVideo(entry.video.fileName)">播放</button>
            </div>
          </div>
          <label class="library-search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="7"/><path stroke-linecap="round" d="m20 20-4-4"/></svg><input v-model="searchQuery" type="search" aria-label="搜索视频标题或作者" placeholder="搜索标题、作者或舞蹈…" /></label>
          <div class="library-tabs" role="group" aria-label="媒体库筛选"><button v-for="filter in filters" :key="filter.value" type="button" :class="{ 'is-active': libraryFilter === filter.value }" :aria-pressed="libraryFilter === filter.value" @click="libraryFilter = filter.value">{{ filter.label }}<span v-if="filter.value === 'favorites'">{{ videos.filter(isFavorite).length }}</span></button></div>
          <div class="category-bar">
            <select v-model="category" class="filter-select" aria-label="按分类筛选">
              <option value="">全部分类</option>
              <option value="none">未分类 · {{ counts.get('none') || 0 }}</option>
              <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }} · {{ counts.get(c.id) || 0 }}</option>
            </select>
            <VideoCategories :categories="categories" :results="filteredVideos" :counts="counts" :revision="revision" :commit="changeCategories" />
            <button v-if="currentVideo" type="button" :aria-expanded="advanced" @click="advanced = !advanced">{{ advanced ? '收起' : '筛选' }}{{ [selectedAuthor, selectedDance, selectedCast, sortMode !== 'recent'].filter(Boolean).length || '' }}</button>
            <div v-if="!currentVideo || advanced" class="library-filters">
              <select v-model="selectedAuthor" aria-label="按作者筛选" class="filter-select">
                <option value="">全部作者</option>
                <option v-for="author in authorList" :key="author" :value="author">{{ author }} · {{ authorVideoCountMap[author] }}</option>
              </select>
              <select v-model="selectedDance" aria-label="按舞蹈筛选" class="filter-select">
                <option value="">全部舞蹈</option>
                <option v-for="dance in danceList" :key="dance" :value="dance">{{ dance }} · {{ danceVideoCountMap[dance] }}</option>
              </select>
              <select v-model="selectedCast" aria-label="按人数筛选" class="filter-select">
                <option value="">全部人数</option>
                <option value="single">单人 · {{ castVideoCountMap.single || 0 }}</option>
                <option value="group">多人 · {{ castVideoCountMap.group || 0 }}</option>
              </select>
              <select v-model="sortMode" aria-label="视频排序" class="filter-select">
                <option value="recent">最近播放</option>
                <option value="popular">最多播放</option>
                <option value="title">标题排序</option>
                <option value="progress">观看进度</option>
              </select>
            </div>
          </div>
          <p v-if="syncError" role="alert" class="text-sm text-rose-700">{{ syncError }} <button @click="refreshCategories(true)">重试</button></p>
          <div class="library-result-row">
            <p class="library-result-count" aria-live="polite">{{ isScanning ? '正在扫描媒体目录…' : `显示 ${filteredVideos.length} 个视频` }}</p>
            <nav class="video-pagination" aria-label="视频分页">
              <select v-model.number="pageSize" aria-label="每页显示数量">
                <option v-for="size in pageSizes" :key="size" :value="size">每页 {{ size }} 个</option>
              </select>
              <button type="button" :disabled="page === 1" @click="page--">上一页</button>
              <select v-model.number="page" aria-label="跳转到视频页">
                <option v-for="n in pageCount" :key="n" :value="n">{{ n }} / {{ pageCount }} 页</option>
              </select>
              <button type="button" :disabled="page === pageCount" @click="page++">下一页</button>
            </nav>
            <div class="library-queue-actions">
              <span v-if="filterQueuePosition" class="library-queue-status">列表 {{ filterQueuePosition }}/{{ filterQueue.length }}</span>
              <button v-if="filterQueue.length" type="button" class="library-queue-stop" aria-label="停止列表播放" @click="stopFilterQueue">停止列表</button>
              <button type="button" class="library-queue-play" :disabled="!filteredVideos.length || isScanning" aria-label="按此列表播放" @click="playFilteredList">按此列表播放</button>
            </div>
          </div>
        </div>
        <VirtualList ref="videoList" :items="pageVideos" :item-key="video => video" :key="showGrid ? 'grid' : 'list'" :class="{ 'video-grid': showGrid }"
          :min-item-width="showGrid ? 220 : 0" :max-columns="6" :estimate="showGrid ? 265 : 128" :gap="showGrid ? 12 : 4"
          :reset-key="JSON.stringify([page, pageSize, category, searchQuery, selectedAuthor, selectedDance, selectedCast, libraryFilter, sortMode])" :reveal-key="currentVideo" label="视频列表" class="video-list">
          <template #default="{ item: video }">
            <div class="library-video" :class="{ 'is-current': currentVideo === video }">
              <button type="button" class="library-video-select" :aria-current="currentVideo === video ? 'true' : undefined" @click="selectVideo(video)">
                <span class="video-thumbnail"><svg class="thumbnail-fallback" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"><rect x="3" y="4" width="18" height="16" rx="3"/><path stroke-linejoin="round" d="m10 8 6 4-6 4V8Z"/></svg>
                  <img v-if="!isNetworkVideo(video) && !failedThumbnails.has(video)" :src="`${API_BASE}/api/video/thumbnail/${encodeURIComponent(video)}?v=${thumbnailRevision}`" alt="" loading="lazy" decoding="async" @error="failedThumbnails.add(video)" />
                  <span v-if="currentVideo === video" class="thumbnail-playing"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" d="M5 10v4m5-8v12m5-15v18m5-11v4"/></svg>{{ isPlaying ? '播放中' : '已暂停' }}</span>
                  <span v-if="currentVideo !== video && getVideoInfo(video)?.duration" class="clip-length">{{ formatTime(getVideoInfo(video).duration) }}</span>
                  <span v-if="getSavedProgress(video) > 0" class="thumbnail-progress"><span :style="{ width: `${Math.min(100, getSavedProgress(video))}%` }"></span></span>
                </span>
                <span class="library-video-copy"><strong>{{ getVideoTitle(video) }}</strong><span class="library-video-author">{{ getVideoAuthor(video) || '未知作者' }}<template v-if="getVideoDance(video)"> · {{ getVideoDance(video) }}</template><template v-if="getVideoCastLabel(video)"> · {{ getVideoCastLabel(video) }}</template></span><span class="library-video-meta">{{ categoryNames.get(assignments.get(video)) || (getVideoPlayCount(video) + " 次播放") }}<span>·</span>{{ isNetworkVideo(video) ? '网络视频' : getVideoOrientationLabel(video) }}</span></span>
              </button>
              <button type="button" class="row-edit" :aria-label="`编辑 ${getVideoTitle(video)}`" @click="openVideoDetails(video)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path stroke-linecap="round" stroke-linejoin="round" d="M4 20h4l10.5-10.5a2 2 0 0 0-4-4L4 16v4Z" /></svg></button>
              <button type="button" class="row-favorite" :class="{ 'is-active': isFavorite(video) }" :aria-label="`${isFavorite(video) ? '取消收藏' : '收藏'} ${getVideoTitle(video)}`" :aria-pressed="isFavorite(video)" @click="toggleFavorite(video)"><svg viewBox="0 0 24 24" :fill="isFavorite(video) ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.6"><path stroke-linecap="round" stroke-linejoin="round" d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9L12 3Z" /></svg></button>
              <button v-if="!isNetworkVideo(video)" type="button" class="row-delete" :aria-label="`删除 ${getVideoTitle(video)}`" @click="removeLocalVideo(video)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path stroke-linecap="round" stroke-linejoin="round" d="M4 7h16M9 7V5h6v2m-7 0 1 13h6l1-13" /></svg></button>
            </div>
          </template>
          <template #empty><div class="library-empty"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3"><rect x="3" y="4" width="18" height="16" rx="3"/><path stroke-linejoin="round" d="m10 8 6 4-6 4V8Z"/></svg><h3>{{ loadError ? '媒体库暂时不可用' : videos.length ? '没有找到匹配的视频' : '媒体库还是空的' }}</h3><p>{{ loadError ? '检查媒体服务后，再试一次。' : videos.length ? '试试其他关键词，或清除筛选。' : '可以上传视频，也可以扫描本地目录，或添加网络视频直链。' }}</p><button v-if="loadError" type="button" @click="loadVideos">重新加载</button><button v-else-if="videos.length" type="button" @click="resetFilters">清除筛选</button><div v-else class="library-empty-actions"><button type="button" :disabled="isScanning || uploadActive" @click="handleScanAndUpdate">{{ isScanning ? '正在扫描…' : '扫描媒体目录' }}</button><button type="button" :disabled="isScanning || uploadActive" @click="openVideoUpload">上传视频</button></div></div></template>
        </VirtualList>
      </aside>
    </div>
    <PunishmentOverlay v-model:isActive="isPunishmentActive" :punishmentVideoUrl="punishmentVideoUrl" @complete="clearCurrentVideo" />
  </section>
</template>


<script setup>
import { useLibraryPageSize, pageSizes } from '../composables/useLibraryPageSize.js'
import { useVideoViewing } from '../composables/useVideoViewing.js'
import { useVideoCategories } from '../composables/useVideoCategories.js'
import VideoCategories from './VideoCategories.vue'
import VirtualList from './VirtualList.vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { MEDIA_API_BASE, mediaJson } from '../api/client.js'
import { confirmDialog } from '../composables/appDialog.js'
import { VIDEO_UPLOAD_LIMIT, classifyLocalFile, submitVideoFiles, suggestVideoDetails } from '../composables/useVideoUpload.js'
import { applyRouteQuery } from '../composables/useRouteSearch.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'
import PunishmentOverlay from './PunishmentOverlay.vue'

const emit = defineEmits(['update:punishmentVideos'])
const router = useRouter()
const workspaceEl = ref(null)
useVisualHeight(workspaceEl)
const videoList = ref(null)
const failedThumbnails = ref(new Set())
const thumbnailRevision = ref(0)
const API_BASE = MEDIA_API_BASE
const STORAGE_KEYS = {
  playerSize: 'trave-map:video-player-size'
}

const videos = ref([])
const localVideoItems = ref([])
const networkVideos = ref([])
const videoInfoMap = ref(new Map())
const currentVideo = ref(null)
const videoPlayer = ref(null)
const isPlaying = ref(false)
const isScanning = ref(false)
const uploadActive = ref(false)
const uploadEntries = ref([])
const uploadInput = ref(null)
const uploadDialog = ref(null)
const uploadForm = ref({ file: null, title: '', author: '', dance: '', cast: '' })
const uploadQueue = ref([])
const uploadIndex = ref(0)
const uploadFormError = ref('')
const detailDialog = ref(null)
const detailSaving = ref(false)
const detailError = ref('')
const detailForm = ref({ fileName: '', title: '', author: '', dance: '', cast: '', network: false })
const loadError = ref('')
const showNetworkForm = ref(false)
const networkFormError = ref('')
const networkForm = ref({ url: '', title: '', author: '' })
const searchQuery = ref('')
const route = applyRouteQuery(searchQuery)
const selectedAuthor = ref('')
const selectedDance = ref('')
const selectedCast = ref('')
const sortMode = ref('recent')
const libraryFilter = ref('all')
const preferGrid = ref(true)
const showGrid = computed(() => !currentVideo.value && preferGrid.value)
const volume = ref(80)
const playbackRate = ref(1)
const duration = ref(0)
const currentTime = ref(0)
const seekValue = ref(0)
const resolution = ref({ width: 0, height: 0 })
const autoPlayNext = ref(true)
const filterQueue = ref([])
const playerSize = ref('standard')
const { favorites, progressMap, viewingError, toggleFavorite, recordProgress, flushViewing,
  forgetViewing, refreshViewing, initViewing } = useVideoViewing(currentVideo, videoPlayer)
const isPunishmentActive = ref(false)
const punishmentVideoUrl = ref('')
const switchHistory = ref([])
const quizFlowState = ref('idle')
const quizFlowDetail = ref('')
const quizVideoName = ref('')
const preparedQuizId = ref('')
const preparedRunId = ref('')

let watchStartedAt = null
let playReportedForCurrent = false
let progressSaveTimer = null
let quizPollTimer = null
let quizRequestVersion = 0

const filters = [{ value: 'all', label: '全部' }, { value: 'favorites', label: '收藏' }]
const playbackRates = [0.75, 1, 1.25, 1.5, 2]
const playerSizeOptions = [
  { value: 'compact', label: '小窗', description: '较小播放区域，方便同时浏览媒体库' },
  { value: 'standard', label: '自适应', description: '根据横屏、竖屏或方形比例自动匹配尺寸' },
  { value: 'large', label: '大屏', description: '扩大播放区域高度' },
  { value: 'theater', label: '影院', description: '播放器占据整行，媒体库移到下方' }
]
const currentVideoAuthor = computed(() => currentVideo.value ? getVideoAuthor(currentVideo.value) : '')
const currentOrientation = computed(() => {
  const info = currentVideo.value ? getVideoInfo(currentVideo.value) : null
  if (['landscape', 'portrait', 'square'].includes(info?.orientation)) return info.orientation
  const width = resolution.value.width
  const height = resolution.value.height
  if (!width || !height) return 'landscape'
  const ratio = width / height
  if (ratio > 1.1) return 'landscape'
  if (ratio < 0.9) return 'portrait'
  return 'square'
})
const currentOrientationLabel = computed(() => ({ landscape: '横屏', portrait: '竖屏', square: '方形' }[currentOrientation.value] || '未知'))
const playerViewportClass = computed(() => [
  `video-viewport--${currentOrientation.value}`,
  `video-viewport--${playerSize.value}`
])
const playerViewportStyle = computed(() => {
  const info = currentVideo.value ? getVideoInfo(currentVideo.value) : null
  const width = Number(info?.displayWidth) || resolution.value.width
  const height = Number(info?.displayHeight) || resolution.value.height
  if (width > 0 && height > 0) return { aspectRatio: `${width} / ${height}` }
  if (currentOrientation.value === 'portrait') return { aspectRatio: '9 / 16' }
  if (currentOrientation.value === 'square') return { aspectRatio: '1 / 1' }
  return { aspectRatio: '16 / 9' }
})
const resolutionLabel = computed(() => {
  const info = currentVideo.value ? getVideoInfo(currentVideo.value) : null
  const width = Number(info?.displayWidth) || resolution.value.width
  const height = Number(info?.displayHeight) || resolution.value.height
  return width && height ? `${width} × ${height}` : 'HD'
})
const savedProgress = computed(() => currentVideo.value ? getSavedProgress(currentVideo.value) : 0)
const filterQueuePosition = computed(() => {
  const index = filterQueue.value.indexOf(currentVideo.value)
  return index >= 0 ? index + 1 : 0
})
const canPictureInPicture = computed(() => Boolean(document.pictureInPictureEnabled))
const authorVideoCountMap = computed(() => {
  const counts = Object.create(null)
  for (const video of videos.value) {
    const author = getVideoAuthor(video)
    if (author) counts[author] = (counts[author] || 0) + 1
  }
  return counts
})
const authorList = computed(() => Object.keys(authorVideoCountMap.value)
  .sort((a, b) => authorVideoCountMap.value[b] - authorVideoCountMap.value[a]))
const danceVideoCountMap = computed(() => {
  const counts = Object.create(null)
  for (const video of videos.value) {
    const dance = getVideoDance(video)
    if (dance) counts[dance] = (counts[dance] || 0) + 1
  }
  return counts
})
const danceList = computed(() => Object.keys(danceVideoCountMap.value)
  .sort((a, b) => danceVideoCountMap.value[b] - danceVideoCountMap.value[a] || a.localeCompare(b)))
const castVideoCountMap = computed(() => {
  const counts = { single: 0, group: 0 }
  for (const video of videos.value) {
    const cast = getVideoInfo(video)?.cast
    if (cast === 'single' || cast === 'group') counts[cast] += 1
  }
  return counts
})
const headerStats = computed(() => [
  { label: '全部视频', value: videos.value.length },
  { label: '创作者', value: authorList.value.length },
  { label: '累计播放', value: [...videoInfoMap.value.values()].reduce((sum, item) => sum + (item.playCount || 0), 0) }
])
const quizFlowTitle = computed(() => {
  if (quizFlowState.value === 'processing') return '正在截取随机片段'
  if (quizFlowState.value === 'ready') return '随片问答已经准备好'
  if (quizFlowState.value === 'clips_ready') return '片段和关键帧已经准备好'
  return '片段暂时无法截取'
})
const quizFlowPanelClass = computed(() => {
  if (quizFlowState.value === 'ready' || quizFlowState.value === 'clips_ready') return 'border-emerald-200 bg-emerald-50/80'
  if (quizFlowState.value === 'processing') return 'border-violet-200 bg-violet-50/80'
  return 'border-amber-200 bg-amber-50/80'
})

const { categories, assignments, category, revision, syncError, changeCategories, refreshCategories, startSync } = useVideoCategories()
const advanced = ref(false)
const categoryNames = computed(() => new Map(categories.value.map(c => [c.id, c.name])))
const counts = computed(() => {
  const result = new Map()
  for (const file of videos.value) {
    const id = assignments.value.get(file) || 'none'
    result.set(id, (result.get(id) || 0) + 1)
  }
  return result
})

const filteredVideos = computed(() => {
  let list = [...videos.value]
  if (category.value) list = list.filter(file => (assignments.value.get(file) || 'none') === category.value)
  if (selectedAuthor.value) list = list.filter(video => getVideoAuthor(video) === selectedAuthor.value)
  if (selectedDance.value) list = list.filter(video => getVideoDance(video) === selectedDance.value)
  if (selectedCast.value) list = list.filter(video => getVideoInfo(video)?.cast === selectedCast.value)
  if (libraryFilter.value === 'favorites') list = list.filter(isFavorite)
  const query = searchQuery.value.trim().toLowerCase()
  if (query) list = list.filter(video => `${getVideoTitle(video)} ${getVideoAuthor(video)} ${getVideoDance(video)} ${getVideoCastLabel(video)}`.toLowerCase().includes(query))
  if (sortMode.value === 'popular') return list.sort((a, b) => getVideoPlayCount(b) - getVideoPlayCount(a))
  if (sortMode.value === 'title') return list.sort((a, b) => getVideoTitle(a).localeCompare(getVideoTitle(b)))
  if (sortMode.value === 'progress') return list.sort((a, b) => getSavedProgress(b) - getSavedProgress(a))
  return list.sort((a, b) => new Date(getVideoInfo(b)?.lastPlayed || 0) - new Date(getVideoInfo(a)?.lastPlayed || 0))
})

const pageSize = useLibraryPageSize('video')
const browsePage = ref(1)
const playerPage = ref(1)
const page = computed({
  get: () => currentVideo.value ? playerPage.value : browsePage.value,
  set: value => {
    if (currentVideo.value) playerPage.value = value
    else browsePage.value = value
  }
})
const pageCount = computed(() => Math.max(1, Math.ceil(filteredVideos.value.length / pageSize.value)))
const pageVideos = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredVideos.value.slice(start, start + pageSize.value)
})

watch([category, searchQuery, selectedAuthor, selectedDance, selectedCast, libraryFilter, sortMode], () => {
  browsePage.value = playerPage.value = 1
})
watch(pageSize, (size, previous) => {
  const rebase = n => Math.floor((n - 1) * previous / size) + 1
  browsePage.value = rebase(browsePage.value)
  playerPage.value = rebase(playerPage.value)
}, { flush: 'sync' })
watch(pageCount, count => {
  browsePage.value = Math.min(browsePage.value, count)
  playerPage.value = Math.min(playerPage.value, count)
})

// Follow a new selection and the initial reordering after play statistics update.
const playingPage = computed(() => {
  const index = currentVideo.value ? filteredVideos.value.indexOf(currentVideo.value) : -1
  return index < 0 ? 0 : Math.floor(index / pageSize.value) + 1
})
watch([currentVideo, playingPage], ([video, target]) => {
  if (video && target) playerPage.value = target
})

function getVideoInfo(fileName) {
  return videoInfoMap.value.get(fileName)
}

function getVideoTitle(fileName) {
  return getVideoInfo(fileName)?.title || fileName.replace(/\.[^/.]+$/, '')
}

function getVideoOrientationLabel(fileName) {
  const orientation = getVideoInfo(fileName)?.orientation
  return { landscape: '横屏', portrait: '竖屏', square: '方形' }[orientation] || '待识别'
}

function getVideoAuthor(fileName) {
  return getVideoInfo(fileName)?.author || ''
}

function getVideoDance(fileName) {
  return getVideoInfo(fileName)?.dance || ''
}

function getVideoCastLabel(fileName) {
  return { single: '单人', group: '多人' }[getVideoInfo(fileName)?.cast] || ''
}

function getVideoPlayCount(fileName) {
  return getVideoInfo(fileName)?.playCount || 0
}

function getVideoPath(fileName) {
  const info = getVideoInfo(fileName)
  if (info?.sourceType === 'network') return info.url
  return `${API_BASE}/api/video/file/${encodeURIComponent(fileName)}`
}

function isNetworkVideo(fileName) {
  return getVideoInfo(fileName)?.sourceType === 'network'
}

function getSavedProgress(fileName) {
  return progressMap.value[fileName]?.progress || 0
}

function isFavorite(fileName) {
  return Boolean(fileName && favorites.value.includes(fileName))
}


async function scanVideos() {
  const data = await mediaJson('/api/video/scan', { method: 'POST' })
  if (!data?.success || !Array.isArray(data.videos)) throw new Error('扫描返回的数据无效')
  await applyVideoData(data.videos)
  failedThumbnails.value.clear()
  thumbnailRevision.value += 1
}

async function loadVideos() {
  loadError.value = ''
  try {
    const data = await mediaJson('/api/video/info')
    if (!Array.isArray(data?.videos)) throw new Error('媒体库返回的数据无效')
    if (data.videos.length) await applyVideoData(data.videos)
    else await scanVideos()
  } catch (error) {
    loadError.value = error.message || '无法连接本地媒体服务'
  }
}

function openVideoUpload() {
  if (uploadActive.value || isScanning.value) return
  uploadQueue.value = []
  uploadIndex.value = 0
  uploadForm.value = { file: null, title: '', author: '', dance: '', cast: '' }
  uploadFormError.value = ''
  if (uploadInput.value) uploadInput.value.value = ''
  uploadDialog.value?.showModal()
}

function loadUploadItem(index) {
  const item = uploadQueue.value[index]
  if (!item) return
  uploadForm.value = {
    file: item.file,
    title: item.title,
    author: item.author,
    dance: item.dance,
    cast: item.cast,
  }
}

function saveUploadItem() {
  const item = uploadQueue.value[uploadIndex.value]
  if (!item) return
  item.title = uploadForm.value.title
  item.author = uploadForm.value.author
  item.dance = uploadForm.value.dance
  item.cast = uploadForm.value.cast
}

function showUploadItem(nextIndex) {
  saveUploadItem()
  const next = uploadQueue.value[nextIndex]
  if (!next) return
  if (!next.seen) {
    const current = uploadQueue.value[uploadIndex.value]
    next.author = current.author
    next.dance = current.dance
    next.cast = current.cast
    next.seen = true
  }
  uploadIndex.value = nextIndex
  loadUploadItem(nextIndex)
}

function onUploadFilePicked(event) {
  const selected = [...(event.target.files || [])]
  event.target.value = ''
  const skipped = []
  const accepted = []
  for (const file of selected.slice(0, VIDEO_UPLOAD_LIMIT)) {
    const reason = classifyLocalFile(file)
    if (reason) skipped.push(`${file.name}：${reason}`)
    else accepted.push(file)
  }
  for (const file of selected.slice(VIDEO_UPLOAD_LIMIT)) skipped.push(`${file.name}：一次最多上传 10 个视频`)
  if (!accepted.length) {
    uploadQueue.value = []
    uploadIndex.value = 0
    uploadForm.value = { ...uploadForm.value, file: null, title: '' }
    uploadFormError.value = skipped.join('；') || '请先选择视频文件'
    return
  }
  const carried = {
    author: uploadForm.value.author,
    dance: uploadForm.value.dance,
    cast: uploadForm.value.cast,
  }
  uploadQueue.value = accepted.map((file, index) => ({
    file,
    title: suggestVideoDetails(file.name).title,
    author: index === 0 ? carried.author : '',
    dance: index === 0 ? carried.dance : '',
    cast: index === 0 ? carried.cast : '',
    seen: index === 0,
  }))
  uploadIndex.value = 0
  loadUploadItem(0)
  uploadFormError.value = skipped.join('；')
}

function upsertUploadEntry(update) {
  const entries = uploadEntries.value
  const index = entries.findIndex((item) => item.name === update.name && item.phase !== 'done' && item.phase !== 'error')
  if (index === -1) {
    uploadEntries.value = [...entries, update]
    return
  }
  uploadEntries.value = entries.map((item, itemIndex) => (itemIndex === index ? { ...item, ...update } : item))
}

async function submitUploadDialog() {
  if (!uploadQueue.value.length) {
    uploadFormError.value = '请先选择视频文件'
    return
  }
  if (uploadIndex.value < uploadQueue.value.length - 1) {
    showUploadItem(uploadIndex.value + 1)
    return
  }
  saveUploadItem()
  const jobs = uploadQueue.value.map((item) => ({
    file: item.file,
    fields: {
      title: item.title.trim(),
      author: item.author.trim(),
      dance: item.dance.trim(),
      cast: item.cast,
    },
  }))
  uploadDialog.value?.close()
  await startUpload(jobs)
}

async function startUpload(jobs) {
  if (!jobs.length || uploadActive.value || isScanning.value) return
  const libraryWasEmpty = videos.value.length === 0 && !currentVideo.value
  uploadEntries.value = []
  uploadActive.value = true
  try {
    const outcome = await submitVideoFiles(jobs, {
      existingNames: new Set(localVideoItems.value.map((item) => item.fileName.toLowerCase())),
      onUpdate: upsertUploadEntry,
      onSaved: (result) => {
        localVideoItems.value = [
          result.video,
          ...localVideoItems.value.filter((item) => item.fileName !== result.video.fileName),
        ]
        rebuildVideoLibrary()
        upsertUploadEntry({
          name: result.sourceName,
          video: result.video,
          warnings: result.warnings,
          hiddenByFilter: !filteredVideos.value.includes(result.video.fileName),
        })
      },
      onCatalogStale: async () => {
        try {
          await scanVideos()
        } catch (error) {
          loadError.value = error.message || '扫描失败'
        }
      },
    })
    if (libraryWasEmpty && !currentVideo.value) {
      const first = outcome.successes.find((item) => item.autoPlay)
      if (first) await selectVideo(first.video.fileName)
    }
  } finally {
    uploadActive.value = false
  }
}

async function handleScanAndUpdate() {
  if (isScanning.value || uploadActive.value) return
  isScanning.value = true
  loadError.value = ''
  try {
    await scanVideos()
  } catch (error) {
    loadError.value = error.message || '扫描失败'
  } finally {
    isScanning.value = false
  }
}

async function applyVideoData(items) {
  await initViewing(items)
  localVideoItems.value = items.filter(item => item.sourceType !== 'network')
  networkVideos.value = items.filter(item => item.sourceType === 'network' && item.url)
  rebuildVideoLibrary()
  startSync()
}

function openVideoDetails(fileName) {
  const info = getVideoInfo(fileName)
  if (!info) return
  detailForm.value = {
    fileName,
    revision: revision.value,
    originalCategory: assignments.value.get(fileName) || 'none',
    category: assignments.value.get(fileName) || 'none',
    title: info.title || '',
    author: info.author || '',
    dance: info.dance || '',
    cast: info.cast === 'single' || info.cast === 'group' ? info.cast : '',
    network: info.sourceType === 'network',
  }
  detailError.value = ''
  detailDialog.value?.showModal()
}

async function submitVideoDetails() {
  if (detailSaving.value || !detailForm.value.fileName) return
  detailSaving.value = true
  detailError.value = ''
  try {
    const data = await mediaJson('/api/video/details', {
      method: 'PUT',
      body: {
        fileName: detailForm.value.fileName,
        title: detailForm.value.title.trim(),
        author: detailForm.value.author.trim(),
        dance: detailForm.value.dance.trim(),
        cast: detailForm.value.cast,
        ...(detailForm.value.category !== detailForm.value.originalCategory && {
          categoryId: detailForm.value.category,
          categoryRevision: detailForm.value.revision,
        }),
      },
    })
    if (!data?.video) throw new Error(data?.detail || '资料没有保存')
    const item = data.video
    if (item.sourceType === 'network') {
      networkVideos.value = networkVideos.value.map((row) => row.fileName === item.fileName ? item : row)
    } else {
      localVideoItems.value = localVideoItems.value.map((row) => row.fileName === item.fileName ? item : row)
    }
    rebuildVideoLibrary()
    await refreshCategories(true)
    detailDialog.value?.close()
  } catch (error) {
    if (error.status === 409) {
      await refreshCategories(true)
      detailForm.value.revision = revision.value
      detailForm.value.originalCategory = detailForm.value.category = assignments.value.get(detailForm.value.fileName) || 'none'
    }
    detailError.value = error.message || '无法连接本地媒体服务'
  } finally {
    detailSaving.value = false
  }
}

function rebuildVideoLibrary() {
  const items = [...localVideoItems.value, ...networkVideos.value]
  videoInfoMap.value = new Map(items.map(item => [item.fileName, item]))
  videos.value = items.map(item => item.fileName)
  emit('update:punishmentVideos', localVideoItems.value.map(item => item.fileName))
}

async function addNetworkVideo() {
  networkFormError.value = ''
  let parsedUrl
  try {
    parsedUrl = new URL(networkForm.value.url)
    if (!['http:', 'https:'].includes(parsedUrl.protocol)) throw new Error('protocol')
  } catch {
    networkFormError.value = '请输入有效的 HTTP 或 HTTPS 视频地址。'
    return
  }
  const normalizedUrl = parsedUrl.toString()
  const existing = networkVideos.value.find(item => item.url === normalizedUrl)
  if (existing) {
    networkFormError.value = '这个网络视频已经在媒体库中。'
    await selectVideo(existing.fileName)
    return
  }
  let data
  try {
    data = await mediaJson('/api/video/network', {
      method: 'POST',
      body: {
        url: normalizedUrl,
        title: networkForm.value.title || null,
        author: networkForm.value.author || null
      }
    })
    if (!data?.video) throw new Error(data?.detail || '网络视频保存失败')
  } catch (error) {
    networkFormError.value = error.message || '无法连接本地媒体服务。'
    return
  }
  const item = data.video
  networkVideos.value = [item, ...networkVideos.value]
  rebuildVideoLibrary()
  networkForm.value = { url: '', title: '', author: '' }
  showNetworkForm.value = false
  await selectVideo(item.fileName)
}

async function removeLocalVideo(fileName) {
  const info = getVideoInfo(fileName)
  if (!info || info.sourceType === 'network') return
  const accepted = await confirmDialog({
    title: '删除视频',
    message: `永久删除「${getVideoTitle(fileName)}」？文件、封面和播放记录都会去掉，此操作不可撤销。`,
    confirmText: '删除',
    tone: 'danger',
  })
  if (!accepted) return
  if (currentVideo.value === fileName) {
    releaseVideoElement()
    currentVideo.value = null
    isPlaying.value = false
  }
  try {
    await mediaJson(`/api/video/local/${encodeURIComponent(fileName)}`, { method: 'DELETE' })
  } catch (error) {
    loadError.value = error.message || '无法删除视频。'
    return
  }
  if (detailForm.value.fileName === fileName) detailDialog.value?.close()
  localVideoItems.value = localVideoItems.value.filter((item) => item.fileName !== fileName)
  forgetViewing(fileName)
  refreshCategories(true)
  dropFromFilterQueue(fileName)
  rebuildVideoLibrary()
}

async function removeNetworkVideo(fileName) {
  try {
    await mediaJson(`/api/video/network/${encodeURIComponent(fileName)}`, { method: 'DELETE' })
  } catch (error) {
    loadError.value = error.message || '无法删除网络视频。'
    return
  }
  if (currentVideo.value === fileName) {
    releaseVideoElement()
    currentVideo.value = null
    isPlaying.value = false
  }
  networkVideos.value = networkVideos.value.filter(item => item.fileName !== fileName)
  forgetViewing(fileName)
  refreshCategories(true)
  dropFromFilterQueue(fileName)
  rebuildVideoLibrary()
}

function dropFromFilterQueue(fileName) {
  if (!filterQueue.value.includes(fileName)) return
  const next = filterQueue.value.filter(name => name !== fileName)
  filterQueue.value = currentVideo.value && next.includes(currentVideo.value) ? next : []
}

async function reportPlayInfo(fileName, updates) {
  const info = getVideoInfo(fileName)
  if (info) {
    Object.assign(info, updates)
    videoInfoMap.value = new Map(videoInfoMap.value)
  }
  try {
    await mediaJson('/api/video/play-info', { method: 'PUT', body: { fileName, ...updates } })
  } catch {
    // 播放统计失败不打断观看。
  }
}

async function selectVideo(video, options = {}) {
  if (!video || video === currentVideo.value) {
    if (video) togglePlay()
    return
  }
  if (!options.keepQueue && filterQueue.value.length && !filterQueue.value.includes(video)) filterQueue.value = []
  if (!options.fromQueue || !playOrder.value.length) playOrder.value = [...filteredVideos.value]
  flushWatchDuration()
  persistProgress()
  releaseVideoElement()
  if (!options.fromQueue) {
    switchHistory.value = [...switchHistory.value.filter(time => Date.now() - time < 30000), Date.now()]
    if (switchHistory.value.length >= 5 && videos.value.length) {
      if (!filterQueue.value.includes(currentVideo.value)) filterQueue.value = []
      punishmentVideoUrl.value = getVideoPath(videos.value[Math.floor(Math.random() * videos.value.length)])
      isPunishmentActive.value = true
      switchHistory.value = []
      return
    }
  }
  loadError.value = ''
  currentVideo.value = video
  currentTime.value = 0
  duration.value = 0
  seekValue.value = 0
  resolution.value = { width: 0, height: 0 }
  playReportedForCurrent = false
  await nextTick()
  workspaceEl.value?.querySelector('.player-frame')?.scrollIntoView({ block: 'nearest' })
  videoPlayer.value?.play().catch(() => {})
}

function playFilteredList() {
  const list = [...filteredVideos.value]
  if (!list.length) return
  autoPlayNext.value = true
  filterQueue.value = list
  const start = list.includes(currentVideo.value) ? currentVideo.value : list[0]
  if (start === currentVideo.value) {
    videoPlayer.value?.play?.().catch(() => {})
    return
  }
  selectVideo(start, { keepQueue: true })
}

function stopFilterQueue() {
  filterQueue.value = []
}

function nextInFilterQueue() {
  const index = filterQueue.value.indexOf(currentVideo.value)
  if (index < 0) return null
  const available = new Set(videos.value)
  return filterQueue.value.slice(index + 1).find(name => available.has(name)) || null
}

// Playing a file changes its lastPlayed and playCount. Keep navigation stable.
const playOrder = ref([])
watch([category, searchQuery, selectedAuthor, selectedDance, selectedCast, libraryFilter, sortMode, videos, assignments, favorites], () => {
  playOrder.value = []
}, { deep: true })
const sequence = computed(() => {
  if (filterQueue.value.length) return filterQueue.value
  if (!playOrder.value.length) return filteredVideos.value
  const visible = new Set(filteredVideos.value)
  return playOrder.value.filter(file => visible.has(file) || file === currentVideo.value)
})
function adjacent(step) {
  const list = sequence.value
  const index = list.indexOf(currentVideo.value)
  if (!list.length) return
  if (index < 0) return step > 0 ? list[0] : list.at(-1)
  if (list.length > 1) return list[(index + step + list.length) % list.length]
}

function playRandom() {
  filterQueue.value = []
  const pool = filteredVideos.value
  if (!pool.length) return
  const choices = currentVideo.value && pool.length > 1 ? pool.filter(video => video !== currentVideo.value) : pool
  selectVideo(choices[Math.floor(Math.random() * choices.length)])
}

async function playRandomAndPrepareQuiz() {
  filterQueue.value = []
  const filteredLocalVideos = filteredVideos.value.filter(video => !isNetworkVideo(video))
  const pool = filteredLocalVideos.length ? filteredLocalVideos : localVideoItems.value.map(item => item.fileName)
  if (!pool.length || quizFlowState.value === 'processing') return
  const choices = currentVideo.value && pool.length > 1 ? pool.filter(video => video !== currentVideo.value) : pool
  const selected = choices[Math.floor(Math.random() * choices.length)]
  quizVideoName.value = selected
  preparedQuizId.value = ''
  preparedRunId.value = ''
  quizFlowState.value = 'processing'
  quizFlowDetail.value = '正在检查这个视频是否已有可复用片段…'
  const version = ++quizRequestVersion
  await selectVideo(selected)
  try {
    const data = await mediaJson('/api/video-quiz/prepare', {
      method: 'POST', body: { fileName: selected }
    })
    if (version !== quizRequestVersion) return
    handleQuizPrepareState(data, version)
  } catch (error) {
    if (version !== quizRequestVersion) return
    quizFlowState.value = 'error'
    quizFlowDetail.value = error.message || '无法连接视频问答服务'
  }
}

function handleQuizPrepareState(data, version) {
  if (data.status === 'ready') {
    preparedQuizId.value = data.quizId
    quizFlowState.value = 'ready'
    quizFlowDetail.value = data.reused ? '已找到这个视频的现有题库，无需重复截取。' : '随机片段和题目已生成完成。'
    return
  }
  if (data.status === 'clips_ready') {
    preparedRunId.value = data.runId || ''
    quizFlowState.value = 'clips_ready'
    const suffix = preparedRunId.value ? `运行编号：${preparedRunId.value}。` : ''
    quizFlowDetail.value = `${data.detail || '片段与关键帧已经准备完成。'}${suffix}之后可以直接让我完成视觉分析和出题。`
    return
  }
  if ((data.status === 'queued' || data.status === 'processing') && data.jobId) {
    quizFlowState.value = 'processing'
    quizFlowDetail.value = data.detail || 'FFmpeg 正在随机截取片段并提取关键帧…'
    window.clearTimeout(quizPollTimer)
    quizPollTimer = window.setTimeout(() => pollQuizJob(data.jobId, version), 1800)
    return
  }
  quizFlowState.value = 'error'
  quizFlowDetail.value = data.detail || '题目生成失败'
}

async function pollQuizJob(jobId, version) {
  if (version !== quizRequestVersion) return
  try {
    const data = await mediaJson(`/api/video-quiz/jobs/${encodeURIComponent(jobId)}`)
    if (version !== quizRequestVersion) return
    handleQuizPrepareState(data, version)
  } catch (error) {
    if (version !== quizRequestVersion) return
    quizFlowState.value = 'error'
    quizFlowDetail.value = error.message || '生成任务中断'
  }
}

function openPreparedQuiz() {
  if (!preparedQuizId.value) return
  router.push({ name: 'videoQuiz', query: { quiz: preparedQuizId.value } })
}

function dismissQuizFlow() {
  quizFlowState.value = 'idle'
  quizFlowDetail.value = ''
}

function onLoadedMetadata() {
  if (!videoPlayer.value || !currentVideo.value) return
  duration.value = videoPlayer.value.duration || 0
  resolution.value = { width: videoPlayer.value.videoWidth, height: videoPlayer.value.videoHeight }
  const info = getVideoInfo(currentVideo.value)
  if (info?.sourceType === 'network') {
    const ratio = resolution.value.width / resolution.value.height
    Object.assign(info, {
      width: resolution.value.width,
      height: resolution.value.height,
      displayWidth: resolution.value.width,
      displayHeight: resolution.value.height,
      duration: duration.value,
      aspectRatio: Number.isFinite(ratio) ? Number(ratio.toFixed(4)) : 0,
      orientation: ratio > 1.1 ? 'landscape' : ratio < 0.9 ? 'portrait' : 'square',
      orientationLabel: ratio > 1.1 ? '横屏' : ratio < 0.9 ? '竖屏' : '方形'
    })
    videoInfoMap.value = new Map(videoInfoMap.value)
    reportPlayInfo(currentVideo.value, {
      width: info.width,
      height: info.height,
      displayWidth: info.displayWidth,
      displayHeight: info.displayHeight,
      duration: info.duration,
      aspectRatio: info.aspectRatio,
      orientation: info.orientation,
      orientationLabel: info.orientationLabel
    })
  }
  videoPlayer.value.volume = volume.value / 100
  videoPlayer.value.playbackRate = playbackRate.value
  const saved = progressMap.value[currentVideo.value]
  if (saved?.time && saved.progress < 95 && saved.time < duration.value - 3) videoPlayer.value.currentTime = saved.time
}

function onVideoError() {
  const player = videoPlayer.value
  if (!currentVideo.value || !player?.getAttribute('src') || player.error?.code === 1) return
  isPlaying.value = false
  flushWatchDuration()
  persistProgress()
  loadError.value = isNetworkVideo(currentVideo.value)
    ? '网络视频无法播放。请确认填写的是视频文件直链，并检查来源网站是否允许外部播放。'
    : '本地视频无法播放。请检查文件是否仍然存在、是否损坏，或编码是否受浏览器支持。'
}

function onPlay() {
  isPlaying.value = true
  watchStartedAt = Date.now()
  if (!playReportedForCurrent && currentVideo.value) {
    playReportedForCurrent = true
    const info = getVideoInfo(currentVideo.value)
    reportPlayInfo(currentVideo.value, { playCount: (info?.playCount || 0) + 1, lastPlayed: new Date().toISOString() })
  }
}

function onPause() {
  isPlaying.value = false
  flushWatchDuration()
  persistProgress()
}

function onTimeUpdate() {
  if (!videoPlayer.value || !currentVideo.value) return
  currentTime.value = videoPlayer.value.currentTime || 0
  duration.value = videoPlayer.value.duration || duration.value
  seekValue.value = duration.value ? currentTime.value / duration.value * 100 : 0
  if (!Number.isFinite(duration.value) || duration.value <= 0 || videoPlayer.value.ended) return
  const point = progressMap.value[currentVideo.value]
  if (point?.time === currentTime.value || (!point && !currentTime.value)) return
  recordProgress(currentVideo.value, { time: currentTime.value, progress: Math.min(100, seekValue.value) })
  scheduleProgressSave()
}

function onEnded() {
  // Capture the next item before completion changes filters or sort order.
  const queued = filterQueue.value.length > 0
  const queuedNext = queued && autoPlayNext.value ? nextInFilterQueue() : null
  const list = sequence.value
  const index = list.indexOf(currentVideo.value)
  const liveNext = autoPlayNext.value && !queued && list.length > 1 && index >= 0
    ? list[(index + 1) % list.length] : null
  const nextVideo = queued ? queuedNext : liveNext
  flushWatchDuration()
  isPlaying.value = false
  if (currentVideo.value) {
    recordProgress(currentVideo.value, { time: 0, progress: 100 })
    persistProgress()
  }
  if (nextVideo) selectVideo(nextVideo, { fromQueue: true, keepQueue: true })
  else if (queued && autoPlayNext.value) filterQueue.value = []
}

function flushWatchDuration() {
  if (!watchStartedAt || !currentVideo.value) return
  const seconds = Math.floor((Date.now() - watchStartedAt) / 1000)
  watchStartedAt = null
  if (seconds > 0) {
    const info = getVideoInfo(currentVideo.value)
    reportPlayInfo(currentVideo.value, { watchDuration: (info?.watchDuration || 0) + seconds })
  }
}

function scheduleProgressSave() {
  if (progressSaveTimer !== null) return
  progressSaveTimer = window.setTimeout(persistProgress, 5000)
}

function persistProgress() {
  window.clearTimeout(progressSaveTimer)
  progressSaveTimer = null
  flushViewing()
}

function releaseVideoElement() {
  const player = videoPlayer.value
  if (!player) return
  try {
    player.pause()
    player.removeAttribute('src')
    player.load()
  } catch {
    // 节点销毁期间忽略浏览器媒体错误。
  }
}

function handlePageHidden() {
  if (!document.hidden) return
  if (videoPlayer.value && !videoPlayer.value.paused) videoPlayer.value.pause()
  persistProgress()
}

function togglePlay() {
  if (!videoPlayer.value) return
  if (videoPlayer.value.paused) videoPlayer.value.play().catch(() => {})
  else videoPlayer.value.pause()
}

function seekVideo() {
  if (videoPlayer.value && duration.value) videoPlayer.value.currentTime = seekValue.value / 100 * duration.value
}

function setVolume() {
  if (videoPlayer.value) videoPlayer.value.volume = volume.value / 100
}

function syncVolume() {
  if (videoPlayer.value) volume.value = Math.round(videoPlayer.value.volume * 100)
}

function setPlaybackRate() {
  if (videoPlayer.value) videoPlayer.value.playbackRate = playbackRate.value
}

function setPlayerSize(size) {
  if (!playerSizeOptions.some(option => option.value === size)) return
  playerSize.value = size
  localStorage.setItem(STORAGE_KEYS.playerSize, size)
}

async function togglePictureInPicture() {
  if (!videoPlayer.value || !document.pictureInPictureEnabled) return
  if (document.pictureInPictureElement) await document.exitPictureInPicture()
  else await videoPlayer.value.requestPictureInPicture()
}

function enterFullscreen() {
  videoPlayer.value?.requestFullscreen?.()
}

function returnToLibrary() {
  if (route.query.file) {
    const { file, ...query } = route.query
    router.replace({ query })
  }
  stopFilterQueue()
  flushWatchDuration()
  persistProgress()
  clearCurrentVideo()
}

function clearCurrentVideo() {
  releaseVideoElement()
  currentVideo.value = null
  isPlaying.value = false
}

async function locateCurrentVideo() {
  if (!filteredVideos.value.includes(currentVideo.value)) resetFilters()
  await nextTick()
  playerPage.value = playingPage.value || 1
  await nextTick()
  videoList.value?.scrollToKey(currentVideo.value)
  workspaceEl.value?.querySelector('.library-video.is-current')?.scrollIntoView({ block: 'nearest' })
}

function resetFilters() {
  category.value = ''
  searchQuery.value = ''
  selectedAuthor.value = ''
  selectedDance.value = ''
  selectedCast.value = ''
  libraryFilter.value = 'all'
}

function formatTime(seconds) {
  if (!Number.isFinite(seconds)) return '00:00'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}

function formatWatchDuration(seconds) {
  if (!seconds) return '0 分钟'
  const hours = Math.floor(seconds / 3600)
  const mins = Math.floor(seconds % 3600 / 60)
  return hours ? `${hours} 小时 ${mins} 分钟` : `${Math.max(1, mins)} 分钟`
}

watch([videos, () => route.query.file], () => {
  const file = route.query.file
  if (typeof file === 'string' && videos.value.includes(file) && currentVideo.value !== file) selectVideo(file)
})

onMounted(() => {
  try {
    const savedPlayerSize = localStorage.getItem(STORAGE_KEYS.playerSize)
    if (playerSizeOptions.some(option => option.value === savedPlayerSize)) playerSize.value = savedPlayerSize
  } catch {
    // Player size is optional.
  }
  loadVideos()
  document.addEventListener('visibilitychange', handlePageHidden)
  window.addEventListener('pagehide', persistProgress)
})

onBeforeUnmount(() => {
  quizRequestVersion += 1
  window.clearTimeout(quizPollTimer)
  flushWatchDuration()
  persistProgress()
  releaseVideoElement()
  document.removeEventListener('visibilitychange', handlePageHidden)
  window.removeEventListener('pagehide', persistProgress)
})
</script>

<style scoped>
.video-workspace {
  --video-accent: #4f46e5;
  --video-text: #202330;
  --video-muted: #686d7c;
  --video-border: #e6e7ed;
  --video-surface: #fff;
  font-size: 16px;
  line-height: 1.6;
  color: var(--video-text);
  min-width: 0;
  font-family: "Inter", "PingFang SC", "Microsoft YaHei", sans-serif;
}
.video-workspace ::selection { background: #dedbff; color: #29206c; }
.video-workspace :is(button, input, select):focus-visible { outline: 3px solid #8178ed; outline-offset: 3px; }
.video-workspace button { cursor: pointer; transition: background 160ms ease, color 160ms ease, border-color 160ms ease; }
.video-workspace button:disabled { cursor: not-allowed; opacity: .45; }
.video-workspace svg { width: 18px; height: 18px; flex-shrink: 0; }
.video-page-header { display: flex; justify-content: space-between; align-items: center; gap: 20px; padding: 6px 0 25px; }
.video-page-heading h1 { display: flex; align-items: center; gap: 10px; margin: 0; font-size: 28px; font-weight: 750; letter-spacing: -.03em; }
.page-title-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--video-accent); }
.video-page-heading p { margin-top: 7px; color: var(--video-muted); font-size: 16px; }
.video-page-actions { display: flex; align-items: center; gap: 24px; }
.library-summary { display: flex; gap: 20px; color: var(--video-muted); font-size: 16px; }
.library-summary span { display: flex; gap: 6px; align-items: baseline; }
.library-summary strong { color: var(--video-text); font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; }
.video-primary-button { display: inline-flex; justify-content: center; align-items: center; gap: 9px; min-height: 42px; padding: 0 16px; border-radius: 10px; background: var(--video-accent); color: white; font-size: 16px; font-weight: 650; }
.video-primary-button:hover:not(:disabled) { background: #4338ca; }
.video-error { display: flex; align-items: start; gap: 14px; border: 1px solid #efcf9a; background: #fff8ed; color: #8d4b13; padding: 12px 16px; margin-bottom: 18px; border-radius: 10px; font-size: 16px; }
.video-error span { flex: 1; overflow-wrap: anywhere; }
.video-error button { flex-shrink: 0; text-decoration: underline; text-underline-offset: 3px; }
.watch-layout { display: grid; grid-template-columns: minmax(0, 1fr) 380px; align-items: start; gap: 24px; }
/* Leave room for the shell padding and, on narrow screens, the top navigation. */
.video-workspace--browse {
  display: flex;
  flex-direction: column;
  height: calc(var(--visual-height, 100dvh) - 64px);
}
@media (max-width: 900px) {
  .video-workspace--browse { height: calc(var(--visual-height, 100dvh) - 116px); }
}
.watch-layout.watch-layout--browse { display: flex; flex: 1; min-height: 0; }
.watch-layout--browse .watch-library { position: static; flex: 1; height: 100%; }
@media (min-width: 760px) {
  .watch-layout--browse .library-video-select { align-items: center; gap: 18px; }
  .watch-layout--browse .video-thumbnail { width: 176px; }
  .watch-layout--browse .library-video-copy strong { font-size: 16px; }
}
.watch-main { min-width: 0; }
.player-frame { overflow: hidden; border-radius: 14px; background: #13151c; color: #c4c6d1; }
.player-topline { display: flex; justify-content: space-between; align-items: center; gap: 12px; height: 44px; padding: 0 18px; font-size: 14px; }
.player-status { display: flex; align-items: center; gap: 7px; }
.player-status i { width: 6px; height: 6px; border-radius: 50%; background: #8a8e9e; }
.player-status i.is-playing { background: #64d9ac; }
.player-format { display: flex; gap: 9px; font-variant-numeric: tabular-nums; color: #a2a6b8; }
.video-stage { display: flex; justify-content: center; overflow: hidden; background: #0c0d12; }
.video-viewport { position: relative; width: 100%; max-width: 100%; overflow: hidden; background: #0c0d12; transition: width 240ms cubic-bezier(.16, 1, .3, 1); }
.video-element { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; color-scheme: dark; }
.video-viewport--landscape.video-viewport--compact { width: min(72%, 720px); }
.video-viewport--landscape.video-viewport--standard { width: min(92%, 1080px); }
.video-viewport--portrait.video-viewport--compact { width: min(88%, 260px); }
.video-viewport--portrait.video-viewport--standard { width: min(94%, 340px); }
.video-viewport--portrait.video-viewport--large { width: min(100%, 420px); }
.video-viewport--portrait.video-viewport--theater { width: min(100%, 480px); }
.video-viewport--square.video-viewport--compact { width: min(82%, 360px); }
.video-viewport--square.video-viewport--standard { width: min(94%, 540px); }
.video-viewport--square.video-viewport--large { width: min(100%, 680px); }
.video-viewport--square.video-viewport--theater { width: min(100%, 760px); }
.player-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 54px; padding: 6px 18px; }
.autoplay-control { display: inline-flex; align-items: center; gap: 8px; cursor: pointer; font-size: 14px; }
.autoplay-control input { appearance: none; width: 28px; height: 16px; background: #474b5b; border-radius: 20px; cursor: pointer; transition: background 160ms; }
.autoplay-control input::before { content: ''; display: block; width: 10px; height: 10px; margin: 3px; border-radius: 50%; background: white; transition: transform 160ms ease; }
.autoplay-control input:checked { background: #7165e9; }
.autoplay-control input:checked::before { transform: translateX(12px); }
.player-toolbar-actions { display: flex; align-items: center; gap: 6px; }
.speed-control { display: flex; align-items: center; gap: 8px; font-size: 14px; }
.speed-control select { padding: 5px; border: 0; border-radius: 5px; color: #eeeef4; background: #242631; font-size: 14px; color-scheme: dark; }
.toolbar-divider { height: 16px; width: 1px; background: #353744; margin: 0 3px; }
.player-tool { display: grid; place-items: center; width: 32px; height: 34px; border-radius: 6px; color: #c4c6d1; }
.player-tool:hover:not(:disabled) { background: #30323e; color: white; }
.watch-details { padding: 24px 2px 0; }
.watch-title-row { display: flex; align-items: start; justify-content: space-between; gap: 16px; }
.watch-title-actions { display: flex; flex-shrink: 0; gap: 8px; }
.watch-title-copy { min-width: 0; }
.watch-title-copy h2 { margin: 0; font-size: 24px; font-weight: 700; line-height: 1.5; letter-spacing: -.02em; overflow-wrap: anywhere; }
.watch-metadata { display: flex; flex-wrap: wrap; gap: 5px 16px; margin-top: 8px; color: var(--video-muted); font-size: 16px; font-variant-numeric: tabular-nums; }
.favorite-button { display: inline-flex; align-items: center; justify-content: center; gap: 7px; flex-shrink: 0; min-height: 38px; padding: 0 13px; border: 1px solid #d9dbe5; border-radius: 8px; font-size: 16px; color: #5b6071; background: #fff; }
.favorite-button:hover:not(:disabled), .favorite-button.is-active { background: #efedff; border-color: #ccc7fa; color: var(--video-accent); }
.favorite-button.is-danger:hover:not(:disabled) { background: #fde8ea; border-color: #f0c2c6; color: #c2414d; }
.watch-options { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-top: 24px; padding: 20px 0; border-top: 1px solid var(--video-border); }
.watch-creator { display: flex; align-items: center; gap: 10px; min-width: 0; }
.creator-avatar { display: grid; place-items: center; flex-shrink: 0; width: 36px; height: 36px; border-radius: 50%; background: #e9e6fb; color: #6256a1; font-size: 16px; }
.watch-creator div { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.watch-creator strong { max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 16px; font-weight: 650; }
.watch-creator div > span { color: var(--video-muted); font-size: 14px; }
.player-sizes { display: flex; flex-shrink: 0; gap: 2px; padding: 3px; border: 1px solid var(--video-border); border-radius: 8px; background: #eceef3; }
.player-sizes button { min-height: 30px; padding: 0 10px; border-radius: 5px; color: #626779; font-size: 14px; white-space: nowrap; }
.player-sizes button.is-active { background: #fff; color: var(--video-accent); }
.player-sizes button:hover:not(.is-active) { background: #e0e1eb; }
.watch-library {
  display: flex;
  flex-direction: column;
  height: calc(var(--visual-height, 100dvh) - 130px);
  min-height: 240px;
  position: sticky; top: 20px; min-width: 0; overflow: visible; border: 1px solid var(--video-border); border-radius: 14px; background: var(--video-surface); }
.library-header { flex: none; max-height: calc(100% - 150px); overflow-y: auto; scrollbar-width: thin; padding: 18px 16px 0; }
.library-title-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.library-title-row h2 { display: flex; align-items: center; gap: 8px; min-width: 0; margin: 0; font-size: 17px; font-weight: 700; }
.library-title-row h2 > span { padding: 2px 7px; border-radius: 5px; background: #f0f0f5; color: #686d7c; font-size: 13px; font-weight: 600; font-variant-numeric: tabular-nums; }
.library-tools { display: flex; flex-shrink: 0; gap: 1px; }
.library-upload-input { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); border: 0; }
.upload-dialog { width: min(480px, calc(100vw - 32px)); max-width: min(480px, calc(100vw - 32px)); padding: 22px 22px 18px; border: 1px solid var(--video-border); border-radius: 16px; background: #fff; color: var(--video-text); box-shadow: 0 24px 60px rgba(24, 28, 48, 0.18); }
.upload-dialog-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.upload-dialog h3 { margin: 0; font-size: 18px; font-weight: 700; letter-spacing: -.02em; }
.upload-dialog > p { margin: 8px 0 0; color: var(--video-muted); font-size: 13px; line-height: 1.55; }
.upload-dialog-file { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.upload-dialog-step { flex-shrink: 0; margin: 0; padding: 4px 8px; border-radius: 999px; background: #efedfc; color: var(--video-accent); font-size: 12px; font-weight: 650; line-height: 1.4; white-space: nowrap; }
.upload-file-pick { display: flex; align-items: center; gap: 12px; width: 100%; margin-top: 14px; padding: 12px; border: 1px dashed #d5d3ea; border-radius: 12px; background: #f7f6fd; color: var(--video-text); font: inherit; text-align: left; }
.upload-file-pick:hover { border-color: #b7b1f3; background: #f3f1fc; }
.upload-file-pick.is-chosen { border-style: solid; border-color: #d9d6f2; background: #fbfbfe; }
.upload-file-icon { display: grid; place-items: center; width: 40px; height: 40px; flex-shrink: 0; border-radius: 10px; background: #fff; color: var(--video-accent); box-shadow: inset 0 0 0 1px #e4e1f6; }
.upload-file-copy { display: grid; gap: 2px; min-width: 0; }
.upload-file-copy strong { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; font-weight: 650; }
.upload-file-copy span { color: var(--video-muted); font-size: 12px; line-height: 1.4; }
.upload-fields { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 10px; margin-top: 16px; }
.upload-field-wide { grid-column: 1 / -1; }
.upload-fields label { display: grid; gap: 6px; min-width: 0; color: #5d6273; font-size: 13px; font-weight: 650; }
.upload-fields input, .upload-fields select { width: 100%; min-width: 0; height: 40px; padding: 0 12px; border: 1px solid #e1e2ea; border-radius: 10px; background: #fbfbfd; color: var(--video-text); font-size: 14px; font-weight: 450; }
.upload-fields input:focus, .upload-fields select:focus { border-color: #8b83e8; background: #fff; }
.upload-dialog > .upload-dialog-error { margin: 12px 0 0; color: #c2414d; font-size: 13px; line-height: 1.45; }
.upload-dialog-actions { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px; margin: 18px -22px -18px; padding: 14px 22px 18px; border-top: 1px solid var(--video-border); }
.upload-dialog-actions button { min-height: 36px; padding: 0 14px; border: 1px solid var(--video-border); border-radius: 8px; background: #fff; color: #3c4154; font: inherit; font-size: 14px; font-weight: 650; }
.upload-dialog-actions button:hover:not(:disabled) { background: #f6f6f9; }
.upload-dialog-actions button[type="submit"] { border-color: transparent; background: var(--video-accent); color: #fff; }
.upload-dialog-actions button[type="submit"]:hover:not(:disabled) { background: #4338ca; }
.library-upload-panel { margin-top: 12px; padding: 8px 10px; border: 1px solid #e4e2f4; border-radius: 10px; background: #f7f6fd; }
.library-upload-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; padding: 4px 0; color: #5d6273; font-size: 13px; }
.library-upload-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 650; color: var(--video-text); }
.library-upload-error { color: #c2414d; }
.library-upload-row button { min-height: 28px; padding: 0 8px; border-radius: 6px; color: var(--video-accent); background: #fff; }
.library-action { display: inline-grid; place-items: center; width: 30px; height: 32px; border-radius: 6px; color: #6b7081; }
.library-action.tooltip:hover, .library-action.tooltip:focus-visible { z-index: 5; }
.library-action:hover:not(:disabled), .library-action.is-active { background: #f0edff; color: var(--video-accent); }
.library-action svg { width: 16px; height: 16px; }
.library-search { display: flex; align-items: center; gap: 9px; margin-top: 16px; min-height: 44px; padding: 0 11px; border: 1px solid var(--video-border); border-radius: 8px; background: #f7f8fa; color: #73788b; }
.library-search:focus-within { border-color: #8178ed; }
.library-search input { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; font-size: 14px; color: var(--video-text); caret-color: var(--video-accent); }
.library-search input::placeholder { color: #73788b; }
.library-tabs { display: flex; gap: 22px; margin-top: 15px; border-bottom: 1px solid var(--video-border); }
.library-tabs button { position: relative; display: flex; align-items: center; gap: 5px; min-height: 40px; color: var(--video-muted); font-size: 14px; }
.library-tabs button.is-active { color: var(--video-accent); font-weight: 650; }
.library-tabs button.is-active::after { content: ''; position: absolute; right: 0; bottom: -1px; left: 0; height: 2px; border-radius: 2px; background: var(--video-accent); }
.library-tabs button span { font-size: 12px; color: var(--video-muted); }
.library-filters { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 9px; margin-top: 14px; }
.filter-select { width: 100%; min-width: 0; height: 42px; padding: 0 8px; border: 1px solid var(--video-border); border-radius: 6px; color: #5d6273; background: #fff; font-size: 13px; }
.library-result-row { container-type: inline-size; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 10px; margin: 13px 0 8px; min-width: 0; }
.library-result-row:has(.video-pagination) > :is(.library-result-count, .library-queue-actions) { flex: 1 0 120px; }
.library-result-count { margin: 0; min-width: 0; color: var(--video-muted); font-size: 13px; }
.library-queue-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; align-items: center; gap: 6px; min-width: 0; }
.library-queue-status { color: var(--video-accent); font-size: 13px; font-weight: 650; font-variant-numeric: tabular-nums; white-space: nowrap; }
.library-queue-actions button { min-height: 28px; padding: 0 10px; border: 1px solid var(--video-border); border-radius: 999px; background: #fff; color: #3c4154; font-size: 13px; font-weight: 650; white-space: nowrap; }
.library-queue-actions .library-queue-play { border-color: #d9d6f2; background: #efedfc; color: var(--video-accent); }
.library-queue-actions .library-queue-play:hover:not(:disabled) { background: #e4e0fb; }
.library-queue-actions .library-queue-stop:hover { background: #f6f6f9; }
.video-pagination { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px; }
@container (max-width: 640px) {
  .video-pagination { order: 1; flex-basis: 100%; }
}
.video-pagination :is(button, select) { min-height: 32px; padding: 0 10px; border: 1px solid var(--video-border); border-radius: 7px; background: var(--video-surface); font-size: 13px; font-variant-numeric: tabular-nums; }
@container (max-width: 370px) {
  .video-pagination { gap: 4px; }
  .video-pagination :is(button, select) { padding-inline: 4px; font-size: 12px; }
}
.video-pagination button:enabled:hover { color: var(--video-accent); background: #efedfc; }
.video-pagination button:disabled { opacity: .45; }
.video-list { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior-y: contain; padding: 4px 8px 10px; border-bottom-left-radius: 13px; border-bottom-right-radius: 13px; scrollbar-width: thin; scrollbar-color: #c7cad8 transparent; }
.library-video { position: relative; display: flex; border-radius: 9px; }
.library-video:hover { background: #f6f7fa; }
.library-video.is-current { background: #efedfc; }
.library-video-select { display: flex; align-items: start; gap: 11px; width: 100%; min-width: 0; min-height: 124px; padding: 10px 36px 10px 8px; border-radius: 9px; text-align: left; }
.video-thumbnail { position: relative; display: grid; place-items: center; flex-shrink: 0; width: 112px; aspect-ratio: 16 / 10; overflow: hidden; border-radius: 6px; background: #272b36; color: #a2a6b8; }
.video-thumbnail .thumbnail-fallback { width: 29px; height: 29px; }
.video-thumbnail img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.thumbnail-progress { position: absolute; inset: auto 0 0; height: 3px; background: #ffffff4d; }
.thumbnail-progress > span { display: block; height: 100%; background: #9b90ff; }
.thumbnail-playing { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 5px; color: white; background: #12101c99; font-size: 12px; }
.thumbnail-playing svg { width: 16px; height: 16px; }
.library-video-copy { display: flex; flex-direction: column; min-width: 0; padding-top: 1px; }
.library-video-copy strong { display: -webkit-box; overflow: hidden; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow-wrap: anywhere; font-size: 14px; line-height: 1.45; font-weight: 600; }
.is-current .library-video-copy strong { color: #4436a0; }
.library-video-author { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 5px; color: var(--video-muted); font-size: 13px; }
.library-video-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin-top: 5px; color: var(--video-muted); font-size: 13px; }
.row-edit, .row-favorite, .row-delete { position: absolute; right: 1px; display: grid; place-items: center; width: 28px; height: 32px; border-radius: 5px; color: #777c8e; }
.row-edit { top: 7px; }
.row-favorite { top: 40px; }
.row-delete { top: 73px; }
.row-edit svg, .row-favorite svg, .row-delete svg { width: 15px; height: 15px; }
.row-edit:hover, .row-favorite:hover, .row-favorite.is-active { color: var(--video-accent); background: #e6e2fc; }
.row-delete:hover { color: #c2414d; background: #fde8ea; }
.library-empty { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 270px; padding: 24px 10px; text-align: center; }
.library-empty > svg { width: 36px; height: 36px; margin-bottom: 14px; color: #85899b; }
.library-empty h3 { font-size: 14px; font-weight: 600; }
.library-empty p { margin-top: 8px; color: var(--video-muted); font-size: 13px; }
.library-empty button { margin-top: 20px; padding: 10px 14px; border-radius: 7px; color: var(--video-accent); background: #efedfc; font-size: 14px; }
.library-empty-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; }
.network-input { width: 100%; min-width: 0; height: 44px; padding: 0 10px; border: 1px solid #d4d5e2; border-radius: 7px; color: #334155; background: white; font-size: 14px; }
.watch-layout--theater { grid-template-columns: minmax(0, 1fr); }
.watch-layout--theater .watch-library { position: static; }
@media (min-width: 1600px) { .watch-layout { grid-template-columns: minmax(0, 1fr) 380px; gap: 28px; } .watch-layout--theater { grid-template-columns: minmax(0, 1fr); } }
@media (min-width: 901px) and (max-width: 1200px) { .watch-layout { grid-template-columns: minmax(0, 1fr) 300px; gap: 18px; } .watch-layout--theater { grid-template-columns: minmax(0, 1fr); } .library-summary { display: none; } .video-thumbnail { width: 88px; } .watch-options { align-items: start; flex-direction: column; } }
@media (max-width: 1050px) and (min-width: 901px) { .watch-layout { grid-template-columns: minmax(0, 1fr); } .watch-library { position: static; } .watch-options { flex-direction: row; } }
@media (max-width: 900px) { .watch-layout { grid-template-columns: minmax(0, 1fr); gap: 26px; } .watch-library { position: static; } .library-summary { display: none; } }
/* Desktop portrait films scale from available height, keeping the full frame visible. */
@media (min-width: 901px) {
  .watch-layout--portrait:not(.watch-layout--theater) :is(.player-frame, .watch-details) {
    max-width: 680px;
    margin-inline: auto;
  }
  .watch-layout--portrait .video-stage { align-items: center; }
  .watch-layout--portrait .video-viewport--portrait {
    width: auto;
    height: clamp(280px, calc(100dvh - 380px), 820px);
    max-width: 100%;
    flex-shrink: 1;
    transition: height 240ms cubic-bezier(.16, 1, .3, 1);
  }
  .watch-layout--portrait .video-viewport--compact { height: clamp(240px, calc(100dvh - 480px), 560px); }
  .watch-layout--portrait .video-viewport--large { height: clamp(320px, calc(100dvh - 280px), 1000px); }
  .watch-layout--portrait .video-viewport--theater { height: clamp(360px, calc(100dvh - 260px), 1200px); }
}
@media (max-width: 520px) {
  .video-page-header { align-items: start; flex-direction: column; gap: 14px; padding: 4px 0 20px; }
  .video-page-heading h1 { font-size: 26px; }
  .video-page-heading p { font-size: 14px; }
  .video-primary-button { min-height: 44px; padding: 0 10px; gap: 5px; font-size: 14px; }
  .video-primary-button svg { width: 14px; height: 14px; }
  .player-topline { height: 38px; padding: 0 12px; font-size: 14px; }
  .player-toolbar { padding: 7px 12px; }
  .watch-details { padding-top: 19px; }
  .watch-title-copy h2 { font-size: 22px; }
  .watch-metadata { font-size: 14px; line-height: 1.8; }
  .watch-options { margin-top: 19px; padding-top: 16px; align-items: start; flex-direction: column; }
  .player-sizes { width: 100%; }
  .player-sizes button { flex: 1; min-height: 42px; }
  .watch-library { border-radius: 12px; }
  .library-action { width: 34px; min-height: 36px; }
  .row-edit, .row-favorite, .row-delete { width: 32px; min-height: 36px; }
  .row-favorite { top: 44px; }
  .row-delete { top: 82px; }
  .library-video-select { padding-right: 40px; }
  .library-video-copy strong { font-size: 14px; }
  .video-thumbnail { width: 96px; }
  .library-video-author, .library-video-meta { font-size: 13px; }
  .library-search input, .filter-select, .network-input { font-size: 16px; }
  .upload-fields { grid-template-columns: 1fr; }
  .upload-fields input, .upload-fields select { font-size: 16px; }
}

.transport { display: flex; gap: 4px; }
.transport svg { width: 20px; }
.player-toolbar { flex-wrap: wrap; gap: 6px; }
.autoplay-control { margin-right: auto; }
.category-bar { display: grid; grid-template-columns: minmax(0,1fr) auto auto; align-items: center; gap: 14px; margin-top: 12px; font-size: 14px; }
.category-bar .library-filters { grid-column: 1 / -1; margin-top: 0; }
.watch-layout--browse .category-bar { grid-template-columns: minmax(0, 1fr) auto; }
@media (min-width: 960px) {
  .watch-layout--browse .category-bar { grid-template-columns: minmax(0, 1fr) auto repeat(4, minmax(0, 1fr)); }
  .watch-layout--browse .library-filters { display: contents; }
}
.category-bar > button[aria-expanded=true] { color: var(--video-accent); }
.clip-length { position: absolute; right: 4px; bottom: 5px; padding: 1px 5px; color: white; background: #090a13cc; border-radius: 4px; font: 12px/1.5 system-ui; font-variant-numeric: tabular-nums; }
.library-video-meta { overflow-wrap: anywhere; }
.watch-library { box-shadow: 0 6px 22px #17193206; }
.watch-details { padding-top: 18px; }
.library-tabs { gap: 0; }
.library-tabs button { flex: 1; justify-content: center; }
@media (min-width: 1201px) {
  .watch-layout:not(.watch-layout--theater) { grid-template-columns: minmax(0, 1fr) clamp(375px, 30vw, 465px); }
}
@media (max-width: 600px) {
  .video-page-header { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 8px; padding-bottom: 12px; }
  .video-page-heading h1 { font-size: 22px; }
  .before-play .watch-title-row, .before-play .watch-creator { display: none; }
  .before-play .watch-options { margin: 0; padding: 0; border: 0; }
  .watch-layout { gap: 16px; }
  .player-toolbar-actions { margin-left: auto; }
}
@media (prefers-reduced-motion: reduce) { .video-workspace *, .video-workspace *::before { transition: none !important; animation: none !important; } }

.watch-layout--browse .video-grid .library-video-select {
  flex-direction: column;
  align-items: stretch;
  padding: 8px;
  gap: 10px;
}
.watch-layout--browse .video-grid .video-thumbnail { width: 100%; aspect-ratio: 16 / 9; }
.video-grid .library-video-copy { padding-right: 32px; min-height: 96px; }
.video-grid .row-edit { top: auto; bottom: 72px; }
.video-grid .row-favorite { top: auto; bottom: 40px; }
.video-grid .row-delete { top: auto; bottom: 8px; }
@media (max-width: 480px) {
  .watch-layout--browse .library-title-row { flex-wrap: wrap; }
}
</style>
