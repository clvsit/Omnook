<template>
  <section ref="workspaceEl" class="rss-page">
    <header class="rss-header">
      <div>
        <p class="rss-eyebrow">PERSONAL INFORMATION INBOX</p>
        <h1>信息聚合</h1>
        <p>把分散的信息源汇聚成可处理的个人收件箱。</p>
      </div>
      <div class="rss-header-actions">
        <span v-if="updatedAt" class="rss-updated">更新于 {{ formatTime(updatedAt) }}</span>
        <button
          v-if="failedFeedCount"
          class="rss-button rss-button--ghost"
          :disabled="refreshing"
          @click="retryFailed"
        >
          <RotateCcw :size="16" :class="{ spinning: refreshing }" />
          重试失败源（{{ failedFeedCount }}）
        </button>
        <button class="rss-button rss-button--ghost" :disabled="refreshing || !enabledFeedCount" @click="refreshAll">
          <RefreshCw :size="16" :class="{ spinning: refreshing }" />
          {{ refreshing ? (refreshProgress || '正在刷新') : '刷新全部' }}
        </button>
      </div>
    </header>
    <input
      ref="opmlInput"
      class="rss-file-input"
      type="file"
      accept=".opml,.xml,text/xml,application/xml"
      @change="importOpml"
    />

    <div v-if="notice.text" class="rss-notice" :class="`rss-notice--${notice.type}`">
      <CircleCheck v-if="notice.type === 'success'" :size="17" />
      <TriangleAlert v-else :size="17" />
      <span>{{ notice.text }}</span>
      <button type="button" aria-label="关闭提示" @click="notice.text = ''">×</button>
    </div>

    <div class="rss-toolbar">
      <div class="rss-tabs" role="tablist" aria-label="信息聚合页面">
        <button type="button" role="tab" :aria-selected="activeTab === 'inbox'" :class="{ active: activeTab === 'inbox' }" @click="activeTab = 'inbox'">
          <Inbox :size="16" />内容收件箱
        </button>
        <button type="button" role="tab" :aria-selected="activeTab === 'sources'" :class="{ active: activeTab === 'sources' }" @click="activeTab = 'sources'">
          <Settings2 :size="16" />订阅源管理
        </button>
      </div>
      <template v-if="activeTab === 'inbox'">
        <label class="rss-search">
          <Search :size="17" />
          <input v-model="searchQuery" type="search" placeholder="搜索标题、摘要或作者" />
        </label>
        <select v-model="selectedCategory" aria-label="按分类筛选">
          <option value="">全部分类</option>
          <option v-for="category in categoryRecords" :key="category.name" :value="category.name">
            {{ category.name }}（{{ category.feedCount }}）
          </option>
        </select>
        <select v-model="selectedFeedId" aria-label="按来源筛选">
          <option value="">全部来源</option>
          <option v-for="feed in feeds" :key="feed.id" :value="feed.id">{{ feed.name }}</option>
        </select>
        <div class="rss-date-filter">
          <label>
            {{ statusFilter === 'history' ? '阅读日期' : '日期' }}
            <input type="date" :value="selectedDate" title="按北京时间筛选" @change="setDateFilter($event.target.value)" />
          </label>
          <button v-if="selectedDate" type="button" aria-label="清除日期筛选" title="清除日期筛选" @click="setDateFilter('')">
            <X :size="16" />
          </button>
        </div>
        <button v-if="statusFilter === 'history'" class="rss-button rss-button--quiet" :disabled="loading || clearingHistory || !counts.history" @click="clearHistory">
          <Trash2 :size="16" />清空阅读记录
        </button>
        <button v-else class="rss-button rss-button--quiet" :disabled="loading || items.length === 0" @click="markVisibleRead">
          <CheckCheck :size="16" />本页全部已读
        </button>
        <div
          v-if="selectedFeedId && statusFilter === 'unread'"
          class="rss-retention-controls"
          role="group"
          aria-label="未读内容保留范围"
        >
          <label>
            保留近
            <select v-model.number="retentionMonths" class="rss-retention-select" aria-label="未读保留月数" :disabled="markingOlderRead">
              <option v-for="months in 6" :key="months" :value="months">{{ months }}</option>
            </select>
            个月
          </label>
          <button
            class="rss-button rss-button--ghost"
            :disabled="markingOlderRead"
            :title="`仅处理当前订阅源：将 ${retentionMonths} 个月以前的未读内容全部标为已读，忽略分页和筛选条件`"
            @click="markOlderUnreadRead"
          >
            <CheckCheck :size="16" />{{ markingOlderRead ? '正在处理…' : '执行' }}
          </button>
        </div>
      </template>
      <div v-else class="rss-tab-summary">
        共 {{ feeds.length }} 个来源 · {{ enabledFeedCount }} 个正在更新
        <template v-if="failedFeedCount"> · {{ failedFeedCount }} 个失败</template>
      </div>
    </div>

    <div class="rss-layout">
      <aside class="rss-sidebar">
        <div class="rss-side-section">
          <p class="rss-side-title">快捷视图</p>
          <button
            v-for="view in views"
            :key="view.key"
            class="rss-view-button"
            :class="{ active: activeTab === 'inbox' && statusFilter === view.key }"
            @click="openView(view.key)"
          >
            <component :is="view.icon" :size="17" />
            <span>{{ view.label }}</span>
            <strong>{{ counts[view.key] || 0 }}</strong>
          </button>
        </div>

        <div class="rss-side-section rss-sources">
          <div class="rss-side-heading">
            <p class="rss-side-title">订阅源</p>
            <span>{{ feeds.length }}</span>
          </div>
          <div v-if="feeds.length === 0" class="rss-empty-small">还没有订阅源</div>
          <div v-for="group in sidebarGroups" :key="group.name" class="rss-source-group">
            <button
              type="button"
              class="rss-source-group-title"
              :class="{ active: activeTab === 'inbox' && selectedCategory === group.name }"
              @click="openCategoryFilter(group.name)"
            >
              <span>{{ group.name }}</span>
              <small>{{ group.feeds.length }}</small>
            </button>
            <button
              v-for="feed in group.feeds"
              :key="feed.id"
              class="rss-source"
              :class="{ active: activeTab === 'inbox' && selectedFeedId === feed.id, disabled: !feed.enabled }"
              @click="openFeed(feed.id)"
            >
              <span class="rss-source-icon">{{ feed.name.slice(0, 1).toUpperCase() }}</span>
              <span class="rss-source-copy">
                <span>{{ feed.name }}</span>
                <small>{{ feed.unreadCount }} 未读<template v-if="feed.lastError"> · 失败</template></small>
              </span>
              <TriangleAlert v-if="feed.lastError || feed.autoPaused" :size="15" class="rss-source-error" />
            </button>
          </div>
        </div>
      </aside>

      <main v-if="activeTab === 'inbox'" class="rss-list-panel">
        <div class="rss-list-heading">
          <div>
            <h2>{{ currentViewLabel }}</h2>
            <span>{{ total }} 条内容</span>
          </div>
          <span v-if="loading" class="rss-loading"><LoaderCircle :size="16" class="spinning" />加载中</span>
        </div>

        <RssPaperClassifier v-if="paperFeed" :key="paperFeed.id" :feed-id="paperFeed.id" :date="selectedDate" @changed="loadItems({ keepPreview: true })" />
        <label v-if="paperFeed" class="rss-paper-filter">
          论文领域
          <select v-model="selectedPaperTopic" aria-label="按论文领域筛选">
            <option value="">全部领域</option>
            <option value="unclassified">待分类（{{ paperTopicCounts.unclassified || 0 }}）</option>
            <option v-for="(label, key) in PAPER_TOPICS" :key="key" :value="key">{{ label }}（{{ paperTopicCounts[key] || 0 }}）</option>
          </select>
        </label>

        <div v-if="!loading && items.length === 0" class="rss-empty">
          <Inbox :size="38" />
          <h3>{{ feeds.length ? '这里暂时没有内容' : '添加第一个订阅源' }}</h3>
          <p v-if="!feeds.length">输入 RSS、Atom 或网站地址即可开始。</p>
          <p v-else-if="selectedDate">没有符合 {{ selectedDate }} 和当前筛选条件的内容。</p>
          <p v-else-if="statusFilter === 'history'">打开条目后，阅读记录会按最近阅读时间排列。</p>
          <p v-else>试试切换筛选条件或刷新订阅源。</p>
          <button v-if="!feeds.length" class="rss-button rss-button--primary" @click="activeTab = 'sources'">前往订阅源管理</button>
        </div>

        <VirtualList v-else ref="rssList" :items="items" :estimate="180" item-key="id" label="RSS 内容"
          :reset-key="JSON.stringify([statusFilter, selectedFeedId, selectedCategory, searchQuery, selectedDate, selectedPaperTopic])" class="rss-items">
          <template #default="{ item, index }">
          <h3 v-if="statusFilter === 'unread' && (index === 0 || item.date !== items[index - 1].date)" class="rss-date-heading">
            <time v-if="item.date" :datetime="item.date">{{ item.date }}</time>
            <span v-else>日期未知</span>
          </h3>
          <article
            class="rss-item"
            :class="{ unread: !item.isRead, selected: selectedItem?.id === item.id }"
            @click="selectItem(item)"
          >
            <span class="rss-unread-dot"></span>
            <div class="rss-item-main">
              <div class="rss-item-meta">
                <span>{{ item.feedName }}</span>
                <time v-if="statusFilter === 'history' && item.lastReadAt" :datetime="item.lastReadAt" :title="new Date(item.lastReadAt).toLocaleString('zh-CN')">{{ formatTime(item.lastReadAt) }}阅读</time>
                <time v-else-if="item.date" :datetime="item.date" :title="formatTime(item.published || item.fetchedAt)">{{ item.date }}</time>
                <span v-else class="rss-date-unknown">日期未知</span>
              </div>
              <h3>{{ item.paperClassification?.titleZh || item.title }}</h3>
              <div v-if="item.paperClassification" class="rss-paper-info">
                <p class="rss-paper-original">{{ item.title }}</p>
                <div class="rss-paper-tags"><button v-for="topic in item.paperClassification.topics" :key="topic" type="button" @click.stop="filterPaperTopic(topic, item.feedId)">{{ PAPER_TOPICS[topic] }}</button></div>
                <p>{{ item.paperClassification.takeaway }}</p>
                <small v-if="item.paperClassification.inputTruncated">分类基于截取的摘要</small>
              </div>
              <p>{{ item.summary || '该订阅条目没有提供摘要。' }}</p>
              <div class="rss-item-footer">
                <span>{{ item.author || '未知作者' }}</span>
                <div>
                  <button :class="{ active: item.readLater }" title="稍后阅读" @click.stop="toggleItem(item, 'readLater')"><Clock3 :size="15" /></button>
                  <button :class="{ active: item.isFavorite }" :aria-pressed="item.isFavorite" :title="item.isFavorite ? '取消收藏' : '收藏'" @click.stop="toggleItem(item, 'isFavorite')"><Star :size="15" :fill="item.isFavorite ? 'currentColor' : 'none'" /></button>
                  <button title="归档" @click.stop="setItem(item, { archived: true })"><Archive :size="15" /></button>
                </div>
              </div>
            </div>
          </article>
          </template>
        </VirtualList>

        <button v-if="items.length < total" class="rss-load-more" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : `继续加载（剩余 ${total - items.length} 条）` }}
        </button>
      </main>

      <aside v-if="activeTab === 'inbox'" class="rss-preview" :class="{ 'rss-preview--open': selectedItem }">
        <template v-if="selectedItem">
          <div ref="previewEl" class="rss-preview-content">
            <div class="rss-preview-toolbar">
              <div class="rss-preview-meta">
                <span>{{ selectedItem.feedName }}</span>
                <time v-if="statusFilter === 'history' && selectedItem.lastReadAt" :datetime="selectedItem.lastReadAt">{{ formatTime(selectedItem.lastReadAt) }}阅读</time>
                <time v-else-if="selectedItem.date" :datetime="selectedItem.date" :title="formatTime(selectedItem.published || selectedItem.fetchedAt)">{{ selectedItem.date }}</time>
                <span v-else class="rss-date-unknown">日期未知</span>
              </div>
              <button type="button" class="rss-preview-close" aria-label="关闭预览" @click="selectedItem = null">
                <X :size="18" />关闭
              </button>
            </div>
            <h2>{{ selectedItem.paperClassification?.titleZh || selectedItem.title }}</h2>
            <div v-if="selectedItem.paperClassification" class="rss-paper-info">
              <p class="rss-paper-original">{{ selectedItem.title }}</p>
              <div class="rss-paper-tags"><button v-for="topic in selectedItem.paperClassification.topics" :key="topic" type="button" @click="filterPaperTopic(topic, selectedItem.feedId)">{{ PAPER_TOPICS[topic] }}</button></div>
              <p>{{ selectedItem.paperClassification.takeaway }}</p>
              <small>AI 辅助分类，仅依据{{ selectedItem.paperClassification.inputTruncated ? '截取的' : '' }}标题与摘要，未阅读论文全文。</small>
            </div>
            <p v-if="selectedItem.author" class="rss-preview-author">{{ selectedItem.author }}</p>
            <RssAiSummary
              :key="selectedItem.id"
              :item-id="selectedItem.id"
              :ready="detailReadyId === selectedItem.id"
              :content-error="detailErrorId === selectedItem.id"
            />
            <div
              v-if="selectedItem.contentHtml"
              class="rss-preview-html"
              v-html="selectedItem.contentHtml"
            ></div>
            <p v-else class="rss-preview-summary">{{ selectedItem.summary || '该订阅条目没有提供正文，请前往原文阅读。' }}</p>
          </div>
          <div class="rss-preview-actions" role="group" aria-label="文章操作">
            <a v-if="selectedItem.link" :href="selectedItem.link" target="_blank" rel="noopener noreferrer">
              阅读原文 <ExternalLink :size="15" />
            </a>
            <button type="button" :class="{ active: selectedItem.articlePath }" :disabled="savingArticle" @click="saveToArticles">
              <BookOpen :size="16" />{{ savingArticle ? '正在保存…' : (selectedItem.articlePath ? '在文章库打开' : '存入文章库') }}
            </button>
            <button :class="{ active: selectedItem.isFavorite }" :aria-pressed="selectedItem.isFavorite" @click="toggleItem(selectedItem, 'isFavorite')"><Star :size="16" :fill="selectedItem.isFavorite ? 'currentColor' : 'none'" />{{ selectedItem.isFavorite ? '已收藏' : '收藏' }}</button>
            <button :class="{ active: selectedItem.readLater }" @click="toggleItem(selectedItem, 'readLater')"><Clock3 :size="16" />稍后阅读</button>
            <button @click="setItem(selectedItem, { isRead: !selectedItem.isRead })">
              <MailOpen :size="16" />{{ selectedItem.isRead ? '标为未读' : '标为已读' }}
            </button>
          </div>
        </template>
        <div v-else class="rss-preview-empty">
          <PanelRight :size="34" />
          <p>选择一条内容查看正文</p>
        </div>
      </aside>

      <section v-else class="rss-source-workspace">
        <header class="rss-source-workspace-head">
          <div>
            <p>SUBSCRIPTION SOURCES</p>
            <h2>订阅源管理</h2>
            <span>管理来源、分类、刷新频率和运行状态。</span>
          </div>
          <div class="rss-source-workspace-actions" role="group" aria-label="订阅源管理操作">
            <button class="rss-button rss-button--ghost" :disabled="importing" @click="opmlInput?.click()">
              <Upload :size="16" />{{ importing ? '正在导入…' : '导入 OPML' }}
            </button>
            <button class="rss-button rss-button--ghost" :disabled="!feeds.length" @click="exportOpml">
              <Download :size="16" />导出 OPML
            </button>
            <button class="rss-button rss-button--primary" @click="openAddDialog"><Plus :size="16" />添加订阅</button>
          </div>
        </header>
        <div class="rss-source-table">
          <section class="rss-category-panel">
            <div class="rss-category-panel-head">
              <div>
                <strong>分类</strong>
                <span>新建、重命名、合并或删除分类；删除后源会回到「未分类」。</span>
              </div>
              <button class="rss-button rss-button--ghost" @click="openCategoryDialog('create')"><FolderOpen :size="16" />新建分类</button>
            </div>
            <div class="rss-category-grid">
              <article v-for="category in categoryRecords" :key="category.name" class="rss-category-card">
                <div>
                  <strong>{{ category.name }}</strong>
                  <span>{{ category.feedCount }} 个订阅源</span>
                </div>
                <div class="rss-category-card-actions">
                  <button type="button" :disabled="category.name === DEFAULT_CATEGORY" @click="openCategoryDialog('rename', category)">重命名</button>
                  <button type="button" :disabled="categoryRecords.length < 2" @click="openCategoryDialog('merge', category)">合并</button>
                  <button type="button" class="danger" :disabled="category.name === DEFAULT_CATEGORY" @click="removeCategory(category)">删除</button>
                </div>
              </article>
            </div>
          </section>
          <div v-if="feeds.length === 0" class="rss-empty rss-empty--compact">
            <Settings2 :size="38" /><h3>还没有订阅源</h3><p>使用右上方「添加订阅」，或通过 OPML 批量导入来源。</p>
          </div>
          <section v-for="group in sidebarGroups" :key="group.name" class="rss-source-group-block">
            <h3>{{ group.name }}<small>{{ group.feeds.length }}</small></h3>
            <article v-for="feed in group.feeds" :key="feed.id" class="rss-source-card">
              <div class="rss-source-card-icon">{{ feed.name.slice(0, 1).toUpperCase() }}</div>
              <div class="rss-source-card-main">
                <div class="rss-source-card-title">
                  <strong>{{ feed.name }}</strong>
                  <span :class="feed.autoPaused ? 'paused' : feed.enabled ? 'running' : 'paused'">
                    {{ feed.autoPaused ? '自动停用' : feed.enabled ? '更新中' : '已停用' }}
                  </span>
                  <span v-if="feed.lastError" class="error">获取异常</span>
                </div>
                <a :href="feed.url" target="_blank" rel="noopener noreferrer">{{ feed.url }}</a>
                <div class="rss-source-card-meta">
                  <span>{{ feed.itemCount }} 条内容</span><span>{{ feed.unreadCount }} 条未读</span>
                  <span>每 {{ feed.refreshIntervalMinutes }} 分钟刷新</span>
                  <span v-if="feed.enabled && feed.failureCount">失败 {{ feed.failureCount }} 次后 {{ feed.retryDelayMinutes }} 分钟重试</span>
                  <span v-if="feed.enabled && feed.nextRetryAt && feed.failureCount">下次重试：{{ formatTime(feed.nextRetryAt) }}</span>
                  <span>最近成功：{{ formatTime(feed.lastSuccessAt) }}</span>
                </div>
                <p v-if="feed.lastError" class="rss-source-card-error"><TriangleAlert :size="14" />{{ feed.lastError }}</p>
              </div>
              <div class="rss-source-card-actions">
                <button title="编辑" @click="editFeed(feed)"><Pencil :size="16" /><span>编辑</span></button>
                <button title="立即刷新" @click="refreshOne(feed)"><RefreshCw :size="16" /><span>刷新</span></button>
                <button :title="feed.enabled ? '停用' : '启用'" @click="toggleFeed(feed)">
                  <Pause v-if="feed.enabled" :size="16" /><Play v-else :size="16" /><span>{{ feed.enabled ? '停用' : '启用' }}</span>
                </button>
                <button class="danger" title="删除" @click="removeFeed(feed)"><Trash2 :size="16" /><span>删除</span></button>
              </div>
            </article>
          </section>
        </div>
      </section>
    </div>

    <div v-if="showAddDialog" class="rss-dialog-backdrop" @click.self="closeAddDialog">
      <form class="rss-dialog" @submit.prevent="saveFeed">
        <div class="rss-dialog-heading">
          <div><p>{{ editingFeed ? 'EDIT SUBSCRIPTION' : 'NEW SUBSCRIPTION' }}</p><h2>{{ editingFeed ? '编辑订阅源' : '添加订阅源' }}</h2></div>
          <button type="button" aria-label="关闭" @click="closeAddDialog"><X :size="20" /></button>
        </div>
        <label>
          <span>RSS、Atom 或网站地址</span>
          <div class="rss-discover-input">
            <input v-model.trim="newFeed.url" required type="url" placeholder="https://example.com/feed.xml" />
            <button type="button" :disabled="discovering || !newFeed.url" @click="discoverFeed">
              {{ discovering ? '发现中…' : '自动发现' }}
            </button>
          </div>
        </label>
        <div v-if="discoveredFeeds.length" class="rss-discovered">
          <p>发现 {{ discoveredFeeds.length }} 个订阅地址</p>
          <button v-for="feed in discoveredFeeds" :key="feed.url" type="button" @click="useDiscoveredFeed(feed)">
            <Radio :size="14" />{{ feed.title || feed.type || '订阅源' }}<small>{{ feed.url }}</small>
          </button>
        </div>
        <label><span>显示名称</span><input v-model.trim="newFeed.name" placeholder="留空则自动使用网站名称" /></label>
        <div class="rss-dialog-grid">
          <label>
            <span>分类</span>
            <input v-model.trim="newFeed.category" list="rss-category-options" placeholder="未分类，可输入新分类" />
            <datalist id="rss-category-options">
              <option v-for="category in categoryRecords" :key="category.name" :value="category.name" />
            </datalist>
          </label>
          <label><span>刷新频率</span>
            <select v-model.number="newFeed.refreshIntervalMinutes">
              <option :value="15">每 15 分钟</option><option :value="30">每 30 分钟</option>
              <option :value="60">每小时</option><option :value="360">每 6 小时</option><option :value="1440">每天</option>
            </select>
          </label>
        </div>
        <p v-if="dialogError" class="rss-dialog-error">{{ dialogError }}</p>
        <div class="rss-dialog-actions">
          <button type="button" class="rss-button rss-button--ghost" @click="closeAddDialog">取消</button>
          <button class="rss-button rss-button--primary" :disabled="adding">
            <LoaderCircle v-if="adding" :size="16" class="spinning" />{{ adding ? '正在保存…' : (editingFeed ? '保存修改' : '添加订阅') }}
          </button>
        </div>
      </form>
    </div>

    <div v-if="categoryDialog.visible" class="rss-dialog-backdrop" @click.self="closeCategoryDialog">
      <form class="rss-dialog" @submit.prevent="saveCategoryDialog">
        <div class="rss-dialog-heading">
          <div>
            <p>CATEGORY</p>
            <h2>{{ categoryDialogTitle }}</h2>
          </div>
          <button type="button" aria-label="关闭" @click="closeCategoryDialog"><X :size="20" /></button>
        </div>
        <label v-if="categoryDialog.mode !== 'merge'">
          <span>分类名称</span>
          <input v-model.trim="categoryDialog.name" required maxlength="40" placeholder="例如：研究、资讯" />
        </label>
        <label v-else>
          <span>将「{{ categoryDialog.source }}」合并到</span>
          <select v-model="categoryDialog.target" required>
            <option disabled value="">选择目标分类</option>
            <option v-for="category in mergeTargets" :key="category.name" :value="category.name">{{ category.name }}</option>
          </select>
        </label>
        <p v-if="categoryDialog.error" class="rss-dialog-error">{{ categoryDialog.error }}</p>
        <div class="rss-dialog-actions">
          <button type="button" class="rss-button rss-button--ghost" @click="closeCategoryDialog">取消</button>
          <button class="rss-button rss-button--primary" :disabled="categoryDialog.saving">
            {{ categoryDialog.saving ? '保存中…' : '确定' }}
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  Archive, BookOpen, CheckCheck, CircleCheck, Clock3, Download, ExternalLink, FolderOpen, History, Inbox, LoaderCircle, MailOpen,
  PanelRight, Pause, Pencil, Play, Plus, Radio, RefreshCw, RotateCcw, Search, Settings2, Star, Trash2,
  TriangleAlert, Upload, X,
} from '@lucide/vue'
import { mediaFetch, mediaJson } from '../api/client.js'
import VirtualList from './VirtualList.vue'
import RssAiSummary from './RssAiSummary.vue'
import RssPaperClassifier from './RssPaperClassifier.vue'
import { PAPER_TOPICS, isPaperFeed } from '../rss/paperTopics.js'
import { applyRouteQuery } from '../composables/useRouteSearch.js'
import { useVisualHeight } from '../composables/useVisualHeight.js'

const router = useRouter()
const PAGE_SIZE = 60
const DEFAULT_CATEGORY = '未分类'
const workspaceEl = ref(null)
useVisualHeight(workspaceEl)
const feeds = ref([])
const items = ref([])
const selectedItem = ref(null)
const detailReadyId = ref(null)
const detailErrorId = ref(null)
const previewEl = ref(null)
const activeTab = ref('inbox')
const selectedFeedId = ref('')
const selectedCategory = ref('')
const selectedDate = ref('')
const selectedPaperTopic = ref('')
const paperTopicCounts = ref({})
const paperFeed = computed(() => feeds.value.find(feed => feed.id === selectedFeedId.value && isPaperFeed(feed)))
const statusFilter = ref('unread')
const searchQuery = ref('')
const route = applyRouteQuery(searchQuery)
const counts = ref({ all: 0, unread: 0, favorite: 0, history: 0, later: 0, archived: 0 })
const clearingHistory = ref(false)
const itemWrites = new Map()
let syncTimer, syncBusy = false, writeVersion = 0, revision = ''
const total = ref(0)
const page = ref(1)
const updatedAt = ref(null)
const loading = ref(false)
const loadingMore = ref(false)
const markingOlderRead = ref(false)
const retentionMonths = ref(3)
const refreshing = ref(false)
const adding = ref(false)
const discovering = ref(false)
const importing = ref(false)
const opmlInput = ref(null)
const showAddDialog = ref(false)
const editingFeed = ref(null)
const discoveredFeeds = ref([])
const dialogError = ref('')
const notice = reactive({ type: 'success', text: '' })
const savingArticle = ref(false)
const newFeed = reactive({ name: '', url: '', category: DEFAULT_CATEGORY, refreshIntervalMinutes: 30 })
const categoryRecords = ref([])
const categoryDialog = reactive({
  visible: false,
  mode: 'create',
  name: '',
  source: '',
  target: '',
  error: '',
  saving: false,
})
let searchTimer = null
let listController = null
let listVersion = 0
let detailVersion = 0
let detailController = null
let disposed = false
const refreshProgress = ref('')

const views = [
  { key: 'all', label: '全部内容', icon: Inbox },
  { key: 'unread', label: '未读', icon: MailOpen },
  { key: 'favorite', label: '已收藏', icon: Star },
  { key: 'history', label: '阅读记录', icon: History },
  { key: 'later', label: '稍后阅读', icon: Clock3 },
  { key: 'archived', label: '已归档', icon: Archive },
]
const enabledFeedCount = computed(() => feeds.value.filter((feed) => feed.enabled).length)
const failedFeedCount = computed(() => feeds.value.filter((feed) => feed.autoPaused || (feed.enabled && feed.lastError)).length)
const currentViewLabel = computed(() => views.find((view) => view.key === statusFilter.value)?.label || '全部内容')
const sidebarGroups = computed(() => {
  const groups = []
  const map = new Map()
  for (const category of categoryRecords.value) {
    const group = { name: category.name, feeds: [] }
    map.set(category.name, group)
    groups.push(group)
  }
  for (const feed of feeds.value) {
    const name = feed.category || DEFAULT_CATEGORY
    if (!map.has(name)) {
      const group = { name, feeds: [] }
      map.set(name, group)
      groups.push(group)
    }
    map.get(name).feeds.push(feed)
  }
  return groups.filter((group) => group.feeds.length)
})
const mergeTargets = computed(() => categoryRecords.value.filter((category) => category.name !== categoryDialog.source))
const categoryDialogTitle = computed(() => {
  if (categoryDialog.mode === 'rename') return '重命名分类'
  if (categoryDialog.mode === 'merge') return '合并分类'
  return '新建分类'
})

function showNotice(text, type = 'success') {
  notice.text = text
  notice.type = type
  window.setTimeout(() => { if (notice.text === text) notice.text = '' }, 5000)
}

async function loadFeeds() {
  const data = await mediaJson('/api/rss/feeds')
  feeds.value = data.feeds || []
}

async function loadCategories() {
  const data = await mediaJson('/api/rss/categories')
  categoryRecords.value = data.categories || []
}

async function loadItems({ append = false, keepPreview = false, background = false } = {}) {
  if (append && (loading.value || loadingMore.value)) return
  listController?.abort()
  const controller = new AbortController()
  listController = controller
  const version = ++listVersion
  const startedAt = writeVersion
  const requestedPage = append ? page.value + 1 : 1
  const filterKey = () => JSON.stringify([statusFilter.value, selectedFeedId.value, selectedCategory.value, searchQuery.value.trim(), selectedDate.value, selectedPaperTopic.value])
  const requestedFilter = filterKey()
  if (append) loadingMore.value = true
  else if (!background) loading.value = true
  try {
    if (itemWrites.size) await Promise.allSettled([...itemWrites.values()])
    if (controller.signal.aborted) return
    const params = new URLSearchParams({ status: statusFilter.value, page: String(requestedPage), pageSize: String(PAGE_SIZE), includeContent: 'false' })
    if (selectedFeedId.value) params.set('feedId', selectedFeedId.value)
    if (selectedCategory.value) params.set('category', selectedCategory.value)
    if (searchQuery.value.trim()) params.set('keyword', searchQuery.value.trim())
    if (selectedDate.value) params.set('date', selectedDate.value)
    if (selectedPaperTopic.value) params.set('paperTopic', selectedPaperTopic.value)
    // Keep already loaded pages and the open preview intact during background sync.
    const pages = background ? page.value : 1
    const chunk = Math.min(8, pages)
    if (background) params.set('pageSize', String(PAGE_SIZE * chunk))
    const fetchPage = () => mediaJson(`/api/rss/items?${params}`, { signal: controller.signal, cache: 'no-store' })
    const data = await fetchPage()
    for (let index = chunk; index < pages && data.items.length < data.total; index += chunk) {
      params.set('page', String(index / chunk + 1))
      const next = await fetchPage()
      if (data.revision !== next.revision) return
      data.items.push(...next.items)
    }
    if (disposed || version !== listVersion || requestedFilter !== filterKey()) return
    if (background && startedAt !== writeVersion) return
    if (background) data.items = data.items.slice(0, pages * PAGE_SIZE)
    page.value = background ? Math.max(1, Math.ceil(data.items.length / PAGE_SIZE)) : requestedPage
    if (!append && startedAt === writeVersion && !itemWrites.size) revision = data.revision || ''
    items.value = append ? [...items.value, ...(data.items || []).filter(item => !items.value.some(existing => existing.id === item.id))] : (data.items || [])
    total.value = data.total || 0
    counts.value = data.counts || counts.value
    paperTopicCounts.value = data.paperTopics || {}
    updatedAt.value = data.updatedAt
    if (!append && !keepPreview && selectedItem.value && !items.value.some((item) => item.id === selectedItem.value.id)) selectedItem.value = null
    const selectedRow = items.value.find(item => item.id === selectedItem.value?.id)
    if (selectedItem.value && selectedRow) Object.assign(selectedItem.value, selectedRow)
  } catch (error) {
    if (error.name !== 'AbortError' && version === listVersion) showNotice(error.message || '加载内容失败', 'error')
  } finally {
    if (version === listVersion) {
      loading.value = false
      loadingMore.value = false
    }
  }
}

async function reload() {
  page.value = 1
  await Promise.all([loadFeeds(), loadItems(), loadCategories()])
}

async function selectItem(item) {
  detailController?.abort()
  const controller = new AbortController()
  detailController = controller
  const version = ++detailVersion
  detailReadyId.value = null
  detailErrorId.value = null
  selectedItem.value = { ...item }
  // Persist reading state independently: neither article loading nor AI gates it.
  void setItem(item, { isRead: true }, false, true)
  try {
    const data = await mediaJson(`/api/rss/items/${item.id}`, { signal: controller.signal })
    if (disposed || version !== detailVersion || selectedItem.value?.id !== item.id) return
    selectedItem.value.contentHtml = data.item.contentHtml
    detailReadyId.value = item.id
  } catch (error) {
    if (error.name === 'AbortError') return
    if (version === detailVersion && !disposed) detailErrorId.value = item.id
    if (version === detailVersion && !disposed) showNotice(error.message || '加载正文失败', 'error')
  }
}

async function saveToArticles() {
  const item = selectedItem.value
  if (!item || savingArticle.value) return
  if (item.articlePath) {
    router.push({ path: '/articles', query: { path: item.articlePath } })
    return
  }
  savingArticle.value = true
  try {
    const data = await mediaJson(`/api/rss/items/${encodeURIComponent(item.id)}/save-article`, { method: 'POST' })
    const listed = items.value.find(row => row.id === item.id)
    if (listed) listed.articlePath = data.path
    if (selectedItem.value?.id === item.id) selectedItem.value.articlePath = data.path
    showNotice(data.alreadySaved ? '这篇已经在文章库里' : '已存入文章库，可再用按钮打开')
  } catch (error) {
    showNotice(error.message || '无法存入文章库', 'error')
  } finally {
    savingArticle.value = false
  }
}

async function setItem(item, changes, reloadAfter = true, opened = false) {
  writeVersion++
  const previous = Object.fromEntries(Object.keys(changes).map(key => [key, item[key]]))
  const listed = items.value.find(row => row.id === item.id)
  const readDelta = changes.isRead !== undefined && previous.isRead !== changes.isRead && !item.archived
    ? (changes.isRead ? -1 : 1) : 0
  const feed = feeds.value.find((row) => row.id === item.feedId)
  const previousUnread = counts.value.unread
  const previousFeedUnread = feed?.unreadCount
  counts.value.unread = Math.max(0, previousUnread + readDelta)
  if (feed) feed.unreadCount = Math.max(0, previousFeedUnread + readDelta)
  const appliedUnreadDelta = counts.value.unread - previousUnread
  const appliedFeedDelta = feed ? feed.unreadCount - previousFeedUnread : 0
  Object.assign(item, changes)
  if (listed && listed !== item) Object.assign(listed, changes)
  if (selectedItem.value?.id === item.id) Object.assign(selectedItem.value, changes)
  const write = (itemWrites.get(item.id) || Promise.resolve()).catch(() => {}).then(() =>
    mediaJson(`/api/rss/items/${item.id}`, { method: 'PATCH', keepalive: true, body: opened ? { ...changes, opened: true } : changes }))
  itemWrites.set(item.id, write)
  try {
    const { item: saved } = await write
    if (opened && saved?.lastReadAt) {
      if (!item.lastReadAt) counts.value.history = (counts.value.history || 0) + 1
      item.lastReadAt = saved.lastReadAt
      if (selectedItem.value?.id === item.id) selectedItem.value.lastReadAt = saved.lastReadAt
    }
  } catch (error) {
    counts.value.unread = Math.max(0, counts.value.unread - appliedUnreadDelta)
    const currentFeed = feeds.value.find((row) => row.id === item.feedId)
    if (currentFeed) currentFeed.unreadCount = Math.max(0, currentFeed.unreadCount - appliedFeedDelta)
    Object.assign(item, previous)
    if (listed) Object.assign(listed, previous)
    if (selectedItem.value?.id === item.id) Object.assign(selectedItem.value, previous)
    showNotice(error.message || '更新条目失败', 'error')
    return
  } finally {
    if (itemWrites.get(item.id) === write) itemWrites.delete(item.id)
  }
  if (reloadAfter && !disposed && !loading.value && !loadingMore.value) {
    try {
      await Promise.all([loadFeeds(), loadItems({ keepPreview: true, background: true })])
    } catch (error) {
      showNotice(error.message || '状态已保存，但列表刷新失败', 'error')
    }
  }
}

function toggleItem(item, key) { return setItem(item, { [key]: !item[key] }) }

async function syncReading() {
  if (disposed || document.hidden || syncBusy || loading.value || loadingMore.value ||
      itemWrites.size || clearingHistory.value || refreshing.value || activeTab.value !== 'inbox') return
  syncBusy = true
  const version = listVersion
  const startedAt = writeVersion
  const params = new URLSearchParams({ revision })
  if (selectedItem.value) params.set('itemId', selectedItem.value.id)
  try {
    const state = await mediaJson(`/api/rss/reading?${params}`, { cache: 'no-store' })
    if (disposed || version !== listVersion || startedAt !== writeVersion || !state.revision || state.revision === revision) return
    if (state.selected && state.selected.id === selectedItem.value?.id) Object.assign(selectedItem.value, state.selected)
    await Promise.all([loadFeeds(), loadItems({ keepPreview: true, background: true })])
  } catch {
    // Keep the current article readable until the next successful check.
  } finally {
    syncBusy = false
  }
}

async function clearHistory() {
  if (clearingHistory.value || !window.confirm('清空所有设备的全部阅读记录？收藏、稍后阅读和已读标记会保留。')) return
  clearingHistory.value = true
  writeVersion++
  try {
    await Promise.allSettled([...itemWrites.values()])
    await mediaJson('/api/rss/reading/history', { method: 'DELETE' })
    if (selectedItem.value) selectedItem.value.lastReadAt = null
    await loadItems()
    showNotice('阅读记录已清空')
  } catch (error) {
    showNotice(error.message || '清空阅读记录失败', 'error')
  } finally {
    clearingHistory.value = false
  }
}

function filterPaperTopic(topic, feedId) {
  selectedFeedId.value = feedId
  selectedPaperTopic.value = topic
}

function openView(view) {
  activeTab.value = 'inbox'
  statusFilter.value = view
}

function openFeed(feedId) {
  activeTab.value = 'inbox'
  selectedFeedId.value = selectedFeedId.value === feedId ? '' : feedId
}

function openCategoryFilter(name) {
  activeTab.value = 'inbox'
  selectedCategory.value = selectedCategory.value === name ? '' : name
}

function setDateFilter(date) {
  if (selectedDate.value === date) return
  selectedDate.value = date
  items.value = []
  total.value = 0
  selectedItem.value = null
}

async function markVisibleRead() {
  const ids = items.value.filter((item) => !item.isRead).map((item) => item.id)
  if (!ids.length) return showNotice('本页内容已经全部读过')
  await mediaJson('/api/rss/items/batch', { method: 'POST', body: { ids, isRead: true } })
  showNotice(`已将 ${ids.length} 条内容标为已读`)
  await reload()
}

async function markOlderUnreadRead() {
  if (markingOlderRead.value || statusFilter.value !== 'unread' || !selectedFeedId.value) return
  const feed = feeds.value.find((row) => row.id === selectedFeedId.value)
  if (!feed) return
  const months = retentionMonths.value
  if (!Number.isInteger(months) || months < 1 || months > 6) return showNotice('请选择 1 到 6 个月', 'error')
  if (!window.confirm(`将「${feed.name}」${months} 个月以前的未读内容全部标为已读？\n按北京时间回溯 ${months} 个自然月，范围为此订阅源的所有分页和日期，忽略当前搜索筛选。`)) return
  markingOlderRead.value = true
  try {
    const result = await mediaJson(`/api/rss/feeds/${encodeURIComponent(feed.id)}/read-older?months=${months}`, { method: 'POST' })
    showNotice(result.updated ? `「${feed.name}」已将 ${result.updated} 条超过 ${months} 个月的内容标为已读` : `「${feed.name}」没有超过 ${months} 个月的未读内容`)
    await Promise.all([loadFeeds(), loadItems()])
  } catch (error) {
    showNotice(error.message || '批量标为已读失败', 'error')
  } finally {
    markingOlderRead.value = false
  }
}

async function exportOpml() {
  try {
    const response = await mediaFetch('/api/rss/opml')
    if (!response.ok) throw new Error('导出 OPML 失败')
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'myhome-rss.opml'
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
    showNotice('已导出当前订阅源')
  } catch (error) {
    showNotice(error.message || '导出 OPML 失败', 'error')
  }
}

async function importOpml(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  importing.value = true
  try {
    const xml = await file.text()
    const data = await mediaJson('/api/rss/opml', { method: 'POST', body: { xml } })
    const failed = data.failed || 0
    const parts = [`已导入 ${data.imported || 0} 个订阅源`]
    if (data.skipped) parts.push(`跳过 ${data.skipped} 个重复项`)
    if (failed) parts.push(`${failed} 个无效地址`)
    showNotice(`${parts.join('，')}。新订阅将在后台刷新，也可点击「刷新全部」。`, failed ? 'error' : 'success')
    await reload()
  } catch (error) {
    showNotice(error.message || '导入 OPML 失败', 'error')
  } finally {
    importing.value = false
  }
}

async function refreshAll() {
  refreshing.value = true
  try {
    const result = await runRefreshJob(false)
    if (!result) return
    const failures = (result.results || []).filter((row) => !row.success).length
    showNotice(failures ? `刷新完成，${failures} 个来源获取失败` : `刷新完成，新增 ${result.newItems || 0} 条`, failures ? 'error' : 'success')
    await reload()
  } catch (error) {
    showNotice(error.message || '刷新失败', 'error')
  } finally {
    refreshing.value = false
    refreshProgress.value = ''
  }
}

async function retryFailed() {
  if (!failedFeedCount.value) return showNotice('当前没有失败的订阅源')
  refreshing.value = true
  try {
    const result = await runRefreshJob(true)
    if (!result) return
    if (!(result.results || []).length) {
      showNotice('没有需要重试的订阅源')
    } else {
      const failures = result.results.filter((row) => !row.success).length
      const paused = result.results.filter((row) => row.autoPaused).length
      showNotice(
        failures
          ? `重试完成，${failures} 个仍失败${paused ? `，${paused} 个已自动停用` : ''}`
          : `重试完成，新增 ${result.newItems || 0} 条`,
        failures ? 'error' : 'success',
      )
    }
    await reload()
  } catch (error) {
    showNotice(error.message || '重试失败', 'error')
  } finally {
    refreshing.value = false
    refreshProgress.value = ''
  }
}

async function refreshOne(feed) {
  const result = await mediaJson(`/api/rss/feeds/${feed.id}/refresh?force=true`, { method: 'POST' })
  showNotice(result.success ? `「${feed.name}」刷新完成，新增 ${result.newItems} 条` : result.error, result.success ? 'success' : 'error')
  await reload()
}

async function toggleFeed(feed) {
  await mediaJson(`/api/rss/feeds/${feed.id}`, { method: 'PATCH', body: { enabled: !feed.enabled } })
  showNotice(feed.enabled ? `已停用「${feed.name}」` : `已启用「${feed.name}」`)
  await loadFeeds()
}

async function removeFeed(feed) {
  if (!window.confirm(`删除订阅源「${feed.name}」？已收藏条目会被保留。`)) return
  await mediaJson(`/api/rss/feeds/${feed.id}?keepFavorites=true`, { method: 'DELETE' })
  if (selectedFeedId.value === feed.id) selectedFeedId.value = ''
  if (selectedItem.value?.feedId === feed.id && !selectedItem.value.isFavorite) selectedItem.value = null
  showNotice(`已删除「${feed.name}」`)
  await reload()
}

async function discoverFeed() {
  discovering.value = true
  dialogError.value = ''
  try {
    const data = await mediaJson('/api/rss/discover', { method: 'POST', body: { url: newFeed.url } })
    discoveredFeeds.value = data.feeds || []
    if (data.siteTitle && !newFeed.name) newFeed.name = data.siteTitle
    if (discoveredFeeds.value.length === 1) useDiscoveredFeed(discoveredFeeds.value[0])
  } catch (error) {
    dialogError.value = error.message || '没有发现订阅地址'
  } finally {
    discovering.value = false
  }
}

function useDiscoveredFeed(feed) {
  newFeed.url = feed.url
  if (!newFeed.name && feed.title) newFeed.name = feed.title
}

function openAddDialog() {
  editingFeed.value = null
  showAddDialog.value = true
}

function editFeed(feed) {
  editingFeed.value = feed
  Object.assign(newFeed, {
    name: feed.name,
    url: feed.url,
    category: feed.category,
    refreshIntervalMinutes: feed.refreshIntervalMinutes,
  })
  showAddDialog.value = true
}

async function saveFeed() {
  adding.value = true
  dialogError.value = ''
  try {
    const previousUrl = editingFeed.value?.url
    const data = editingFeed.value
      ? await mediaJson(`/api/rss/feeds/${editingFeed.value.id}`, { method: 'PATCH', body: { ...newFeed } })
      : await mediaJson('/api/rss/feeds', { method: 'POST', body: { ...newFeed } })
    const wasEditing = Boolean(editingFeed.value)
    const editedId = editingFeed.value?.id
    const urlChanged = wasEditing && previousUrl !== newFeed.url
    closeAddDialog()
    if (urlChanged && editedId) await mediaJson(`/api/rss/feeds/${editedId}/refresh`, { method: 'POST' })
    const failed = !wasEditing && data.refresh?.success === false
    showNotice(failed ? `订阅已保存，但首次获取失败：${data.refresh.error}` : (wasEditing ? '订阅修改已保存' : '订阅添加成功'), failed ? 'error' : 'success')
    await reload()
  } catch (error) {
    dialogError.value = error.message || '添加订阅失败'
  } finally {
    adding.value = false
  }
}

function closeAddDialog() {
  showAddDialog.value = false
  editingFeed.value = null
  dialogError.value = ''
  discoveredFeeds.value = []
  Object.assign(newFeed, { name: '', url: '', category: DEFAULT_CATEGORY, refreshIntervalMinutes: 30 })
}

function openCategoryDialog(mode, category = null) {
  categoryDialog.visible = true
  categoryDialog.mode = mode
  categoryDialog.name = mode === 'rename' ? category?.name || '' : ''
  categoryDialog.source = category?.name || ''
  categoryDialog.target = ''
  categoryDialog.error = ''
  categoryDialog.saving = false
}

function closeCategoryDialog() {
  categoryDialog.visible = false
  categoryDialog.error = ''
  categoryDialog.saving = false
}

async function saveCategoryDialog() {
  categoryDialog.saving = true
  categoryDialog.error = ''
  try {
    if (categoryDialog.mode === 'create') {
      await mediaJson('/api/rss/categories', { method: 'POST', body: { name: categoryDialog.name } })
      showNotice(`已创建分类「${categoryDialog.name}」`)
    } else if (categoryDialog.mode === 'rename') {
      const oldName = categoryDialog.source
      await mediaJson('/api/rss/categories/rename', { method: 'POST', body: { oldName, newName: categoryDialog.name } })
      if (selectedCategory.value === oldName) selectedCategory.value = categoryDialog.name
      showNotice(`已将「${oldName}」重命名为「${categoryDialog.name}」`)
    } else {
      await mediaJson('/api/rss/categories/merge', { method: 'POST', body: { source: categoryDialog.source, target: categoryDialog.target } })
      if (selectedCategory.value === categoryDialog.source) selectedCategory.value = categoryDialog.target
      showNotice(`已将「${categoryDialog.source}」合并到「${categoryDialog.target}」`)
    }
    closeCategoryDialog()
    await reload()
  } catch (error) {
    categoryDialog.error = error.message || '分类操作失败'
  } finally {
    categoryDialog.saving = false
  }
}

async function removeCategory(category) {
  if (category.name === DEFAULT_CATEGORY) return
  if (!window.confirm(`删除分类「${category.name}」？其中的订阅源会移到「${DEFAULT_CATEGORY}」。`)) return
  await mediaJson('/api/rss/categories/delete', { method: 'POST', body: { name: category.name, reassignTo: DEFAULT_CATEGORY } })
  if (selectedCategory.value === category.name) selectedCategory.value = ''
  showNotice(`已删除分类「${category.name}」`)
  await reload()
}

async function loadMore() {
  if (loading.value || loadingMore.value) return
  await loadItems({ append: true })
}

async function runRefreshJob(failedOnly) {
  let job = await mediaJson(`/api/rss/refresh/jobs?failedOnly=${failedOnly}`, { method: 'POST' })
  const jobId = job.id
  while (job.state === 'running' && !disposed) {
    refreshProgress.value = job.activeFeedIds?.length ? `刷新中（${job.activeFeedIds.length} 个来源）` : '正在刷新'
    await new Promise((resolve) => window.setTimeout(resolve, 1000))
    if (disposed) return null
    job = await mediaJson(`/api/rss/refresh/jobs/${jobId}`)
  }
  refreshProgress.value = ''
  if (disposed) return null
  if (job.state === 'failed') throw new Error(job.error || '刷新失败')
  return job.result
}

function formatTime(value) {
  if (!value) return '尚未更新'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  const seconds = (Date.now() - date.getTime()) / 1000
  if (seconds < 60) return '刚刚'
  if (seconds < 3600) return `${Math.floor(seconds / 60)} 分钟前`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} 小时前`
  if (seconds < 604800) return `${Math.floor(seconds / 86400)} 天前`
  return date.toLocaleDateString('zh-CN')
}

function resetPreviewScroll() {
  if (previewEl.value) {
    previewEl.value.scrollTop = 0
    previewEl.value.scrollLeft = 0
  }
}

watch(() => selectedItem.value?.id, resetPreviewScroll, { flush: 'post' })
watch([() => selectedItem.value?.id, activeTab], ([id, tab]) => {
  if (!id || tab !== 'inbox') { detailVersion++; detailController?.abort() }
}, { flush: 'sync' })
watch(selectedFeedId, () => { selectedPaperTopic.value = '' }, { flush: 'sync' })
watch([statusFilter, selectedFeedId, selectedCategory, selectedDate, selectedPaperTopic], () => {
  window.clearTimeout(searchTimer)
  loadItems()
})
watch(searchQuery, () => {
  window.clearTimeout(searchTimer)
  listController?.abort()
  searchTimer = window.setTimeout(() => loadItems(), 300)
})

function applyStatusQuery() {
  const status = route.query.status
  if (typeof status === 'string' && views.some((view) => view.key === status)) {
    statusFilter.value = status
  }
}

async function openQueryItem() {
  const itemId = route.query.item
  if (typeof itemId !== 'string') return
  const found = items.value.find((item) => item.id === itemId)
  if (found) await selectItem(found)
}

onMounted(async () => {
  syncTimer = window.setInterval(syncReading, 10000)
  window.addEventListener('focus', syncReading)
  document.addEventListener('visibilitychange', syncReading)
  applyStatusQuery()
  if (typeof route.query.q === 'string' && route.query.q.trim()) statusFilter.value = 'all'
  try {
    await reload()
    await openQueryItem()
  } catch (error) {
    showNotice(error.message || 'RSS 服务连接失败', 'error')
  }
})

watch(activeTab, tab => { if (tab === 'inbox') syncReading() })
watch(() => route.query.status, () => {
  applyStatusQuery()
})
watch(() => route.query.item, () => {
  openQueryItem()
})
onBeforeUnmount(() => {
  disposed = true
  window.clearInterval(syncTimer)
  window.removeEventListener('focus', syncReading)
  document.removeEventListener('visibilitychange', syncReading)
  listVersion += 1
  detailVersion += 1
  detailController?.abort()
  listController?.abort()
  window.clearTimeout(searchTimer)
})
</script>

<style scoped>
.rss-paper-filter { display: flex; align-items: center; gap: 10px; padding: 10px 18px; font-size: 13px; color: #536176; border-bottom: 1px solid #e4e8ef; }
.rss-paper-filter select { max-width: 100%; padding: 6px; border: 1px solid #d8e0eb; border-radius: 6px; background: white; }
.rss-paper-info { margin: 8px 0; font-size: 13px; line-height: 1.65; }
.rss-paper-info .rss-paper-original { color: #758197; font-size: 12px; }
.rss-paper-tags { display: flex; flex-wrap: wrap; gap: 5px; margin: 6px 0; }
.rss-paper-tags button { border: 1px solid #d3e0f3; color: #376399; background: #eef4fc; border-radius: 5px; padding: 2px 6px; font: inherit; font-size: 11px; cursor: pointer; }
.rss-paper-info small { color: #7c8798; font-size: 11px; }
.rss-retention-controls, .rss-retention-controls label { display: flex; align-items: center; gap: 8px; }
.rss-retention-controls { flex: 0 0 auto; color: #50596a; font-size: 14px; }
.rss-toolbar .rss-retention-select { min-width: 60px; }
.rss-retention-controls .rss-button { white-space: nowrap; }
.rss-toolbar { flex-wrap: wrap; }
.rss-toolbar > .rss-button { flex-shrink: 0; white-space: nowrap; }
.rss-date-filter, .rss-date-filter label {
  display: flex;
  align-items: center;
  gap: 8px;
}
.rss-date-filter {
  flex-shrink: 0;
  color: #50596a;
  font-size: 14px;
}
.rss-date-filter input {
  min-width: 0;
  padding: 8px 10px;
  border: 1px solid #e3e6ec;
  border-radius: 9px;
  background: #fafbfc;
  font: inherit;
}
.rss-date-filter button {
  display: grid;
  place-items: center;
  padding: 6px;
  border: 1px solid #e3e6ec;
  border-radius: 8px;
  background: white;
  cursor: pointer;
}
.rss-date-heading {
  margin: 0;
  padding: 8px 18px;
  border-bottom: 1px solid #e8ebf0;
  background: #f5f7fa;
  color: #3f4859;
  font-size: 14px;
  font-weight: 700;
}
.rss-item-meta time, .rss-preview-meta time { white-space: nowrap; }
.rss-item-meta .rss-date-unknown, .rss-preview-meta .rss-date-unknown {
  color: inherit;
  font-weight: inherit;
  white-space: nowrap;
}
.rss-page { --chrome: 3.25rem; display: flex; flex-direction: column; box-sizing: border-box; min-height: 880px; height: max(880px, calc(var(--visual-height, 100dvh) - var(--chrome))); overflow: hidden; padding: 0; color: #172033; }
.rss-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; margin-bottom: 22px; }
.rss-eyebrow { margin: 0 0 5px; color: #e85d24; font-size: 10px; font-weight: 800; letter-spacing: .15em; }
.rss-header h1 { margin: 0; font-size: 30px; letter-spacing: -.03em; }
.rss-header p:not(.rss-eyebrow) { margin: 6px 0 0; color: #6d7585; font-size: 14px; }
.rss-header-actions, .rss-toolbar, .rss-button, .rss-item-meta, .rss-item-footer, .rss-preview-meta, .rss-preview-actions, .rss-dialog-actions { display: flex; align-items: center; }
.rss-header-actions { gap: 10px; }.rss-updated { margin-right: 4px; color: #8a92a1; font-size: 12px; }
.rss-button { justify-content: center; gap: 7px; border: 1px solid #dfe3eb; border-radius: 10px; padding: 9px 13px; background: #fff; color: #384154; font-size: 13px; font-weight: 700; cursor: pointer; }
.rss-button:disabled { opacity: .5; cursor: default; }.rss-button--primary { border-color: #e85d24; background: #e85d24; color: white; box-shadow: 0 6px 16px #e85d2430; }.rss-button--quiet { margin-left: auto; background: #f7f8fb; }
.rss-notice { display: flex; align-items: center; gap: 9px; margin-bottom: 14px; padding: 10px 13px; border-radius: 10px; font-size: 13px; }.rss-notice span { flex: 1; }.rss-notice button { border: 0; background: transparent; font-size: 18px; cursor: pointer; }.rss-notice--success { background: #eaf8f1; color: #176d49; }.rss-notice--error { background: #fff0ed; color: #a43b28; }
.rss-toolbar { gap: 10px; margin-bottom: 14px; padding: 11px; border: 1px solid #e4e7ee; border-radius: 14px; background: white; box-shadow: 0 5px 20px #26324a0a; }.rss-tabs { display: flex; flex: 0 0 auto; gap: 3px; padding: 3px; border-radius: 10px; background: #f1f3f6; }.rss-tabs button { display: flex; align-items: center; gap: 6px; border: 0; border-radius: 8px; padding: 7px 10px; background: transparent; color: #737c8c; font-size: 11px; font-weight: 700; cursor: pointer; }.rss-tabs button.active { background: white; color: #d64e1c; box-shadow: 0 2px 8px #25304a12; }.rss-tab-summary { margin-left: 5px; color: #7b8493; font-size: 12px; }.rss-search { display: flex; align-items: center; gap: 8px; width: min(320px, 32%); padding: 0 10px; color: #9aa1ad; }.rss-search input { width: 100%; border: 0; outline: 0; font-size: 13px; }.rss-toolbar select { min-width: 124px; border: 1px solid #e3e6ec; border-radius: 9px; padding: 8px 10px; background: #fafbfc; color: #50596a; font-size: 13px; }
.rss-layout { display: grid; grid-template-columns: 230px minmax(380px, 1fr) minmax(300px, .72fr); min-height: 650px; flex: 1 1 auto; overflow: hidden; border: 1px solid #e1e5ec; border-radius: 16px; background: white; box-shadow: 0 10px 35px #25304a0b; }.rss-sidebar { display: flex; min-height: 0; overflow: hidden; flex-direction: column; border-right: 1px solid #e8ebf0; background: #fafbfc; }
.rss-side-section { padding: 18px 12px 8px; }.rss-side-title { margin: 0 8px 8px; color: #9299a7; font-size: 10px; font-weight: 800; letter-spacing: .1em; text-transform: uppercase; }.rss-view-button { display: grid; grid-template-columns: 20px 1fr auto; align-items: center; width: 100%; margin: 2px 0; border: 0; border-radius: 9px; padding: 9px 10px; background: transparent; color: #5b6475; text-align: left; cursor: pointer; }.rss-view-button.active { background: #fff0e9; color: #cb4917; }.rss-view-button strong { min-width: 22px; border-radius: 9px; padding: 2px 5px; background: #eef0f4; color: #7a8290; font-size: 10px; text-align: center; }.rss-view-button.active strong { background: #ffd9c7; color: #a93c13; }
.rss-sources { min-height: 0; flex: 1; overflow-y: auto; }.rss-side-heading { display: flex; justify-content: space-between; }.rss-side-heading > span { margin-right: 8px; color: #9ca3af; font-size: 11px; }.rss-source-group { margin-bottom: 8px; }.rss-source-group-title { display: flex; align-items: center; justify-content: space-between; width: calc(100% - 8px); margin: 6px 4px 2px; border: 0; border-radius: 8px; padding: 5px 8px; background: transparent; color: #8a92a0; font-size: 11px; font-weight: 800; cursor: pointer; }.rss-source-group-title.active { background: #fff0e9; color: #cb4917; }.rss-source-group-title small { border-radius: 8px; padding: 1px 6px; background: #eef0f4; color: #7a8290; font-size: 10px; }.rss-source { display: flex; align-items: center; gap: 9px; width: 100%; border: 0; border-radius: 10px; padding: 8px; background: transparent; text-align: left; cursor: pointer; }.rss-source:hover,.rss-source.active { background: white; }.rss-source.disabled { opacity: .55; }.rss-source-icon { display: grid; width: 29px; height: 29px; place-items: center; flex: 0 0 29px; border-radius: 8px; background: #27324a; color: white; font-size: 11px; font-weight: 800; }.rss-source-copy { min-width: 0; flex: 1; }.rss-source-copy > span,.rss-source-copy small { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.rss-source-copy > span { color: #3f4859; font-size: 12px; font-weight: 700; }.rss-source-copy small { margin-top: 2px; color: #979eaa; font-size: 10px; }.rss-source-error { flex: 0 0 auto; color: #dc633d; }.rss-manage-button { display: flex; align-items: center; justify-content: center; gap: 7px; margin: 12px; border: 1px solid #e1e4ea; border-radius: 9px; padding: 8px; background: white; color: #687182; font-size: 11px; cursor: pointer; }.rss-manage-button.active { border-color: #f0b89e; background: #fff2ec; color: #cf4b1a; }
.rss-list-panel { display: flex; min-width: 0; min-height: 0; overflow: hidden; flex-direction: column; border-right: 1px solid #e8ebf0; }.rss-list-heading { display: flex; align-items: center; justify-content: space-between; min-height: 65px; flex: 0 0 auto; padding: 0 19px; border-bottom: 1px solid #eceef2; }.rss-list-heading h2 { display: inline; margin: 0 9px 0 0; font-size: 16px; }.rss-list-heading span { color: #949ba7; font-size: 11px; }.rss-loading { display: flex; align-items: center; gap: 5px; }.rss-manage-panel { display: flex; min-height: 210px; height: clamp(210px, 34%, 320px); max-height: 320px; flex: 0 0 clamp(210px, 34%, 320px); overflow: hidden; flex-direction: column; border-bottom: 1px solid #dfe3e9; background: #f7f8fb; box-shadow: inset 0 -8px 18px #25304a08; }.rss-manage-heading { display: flex; align-items: center; justify-content: space-between; min-height: 54px; flex: 0 0 54px; padding: 0 17px; border-bottom: 1px solid #e4e7ec; background: #fff; }.rss-manage-heading strong,.rss-manage-heading span { display: block; }.rss-manage-heading strong { color: #30394a; font-size: 12px; }.rss-manage-heading span { margin-top: 3px; color: #9299a6; font-size: 10px; }.rss-manage-heading button { display: grid; width: 28px; height: 28px; place-items: center; border: 0; border-radius: 7px; background: #f3f4f7; color: #717988; cursor: pointer; }.rss-manage-list { min-height: 0; flex: 1 1 auto; overflow-y: auto; overscroll-behavior: contain; }.rss-manage-row { display: flex; align-items: center; gap: 15px; min-height: 70px; padding: 11px 17px; border-bottom: 1px solid #e7e9ee; }.rss-manage-row > div:first-child { min-width: 0; flex: 1; }.rss-manage-row strong,.rss-manage-row span,.rss-manage-row small { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.rss-manage-row strong { font-size: 12px; }.rss-manage-row span,.rss-manage-row small { margin-top: 3px; color: #8c94a2; font-size: 10px; }.rss-manage-row small:first-of-type { color: #c9563a; }.rss-manage-row > div:last-child { display: flex; flex: 0 0 auto; gap: 5px; }.rss-manage-row button,.rss-item-footer button { border: 0; border-radius: 7px; padding: 6px; background: white; color: #7b8391; cursor: pointer; }.rss-manage-row button:hover { color: #d65323; box-shadow: 0 2px 8px #25304a12; }.rss-manage-row button.danger { color: #cf5943; }
.rss-items { min-height: 0; flex: 1 1 auto; overflow-y: auto; }.rss-item { display: flex; gap: 10px; padding: 16px 18px; border-bottom: 1px solid #edf0f3; background: #fff; cursor: pointer; transition: background .15s; }.rss-item:hover,.rss-item.selected { background: #fafbfc; }.rss-item.selected { box-shadow: inset 3px 0 #e85d24; }.rss-unread-dot { width: 7px; height: 7px; margin-top: 7px; flex: 0 0 7px; border-radius: 50%; }.rss-item.unread .rss-unread-dot { background: #e85d24; }.rss-item-main { min-width: 0; flex: 1; }.rss-item-meta { justify-content: space-between; gap: 12px; color: #949ba8; font-size: 10px; }.rss-item-meta span { color: #dd5b29; font-weight: 700; }.rss-item h3 { margin: 6px 0; color: #4d5565; font-size: 14px; line-height: 1.4; }.rss-item.unread h3 { color: #20293a; font-weight: 800; }.rss-item-main > p { display: -webkit-box; margin: 0; overflow: hidden; color: #7a8290; font-size: 11px; line-height: 1.55; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }.rss-item-footer { justify-content: space-between; margin-top: 10px; color: #9ca3ad; font-size: 10px; }.rss-item-footer > div { display: flex; gap: 2px; }.rss-item-footer button { padding: 4px; background: transparent; }.rss-item-footer button.active { color: #e85d24; }
.rss-empty,.rss-preview-empty { display: grid; min-height: 430px; height: 100%; flex: 1 1 auto; place-content: center; justify-items: center; color: #9ca3af; text-align: center; }.rss-empty h3 { margin: 12px 0 4px; color: #555e6e; }.rss-empty p { margin: 0 0 17px; font-size: 12px; }.rss-empty-small { padding: 18px 8px; color: #9ca3af; font-size: 11px; text-align: center; }.rss-load-more { width: 100%; flex: 0 0 auto; border: 0; border-top: 1px solid #eceef2; padding: 12px; background: #fafbfc; color: #d45424; font-size: 11px; cursor: pointer; }
.rss-file-input { display: none; }
.rss-preview { --preview-padding: 30px; display: flex; flex-direction: column; min-width: 0; min-height: 0; overflow: hidden; background: #fcfcfd; }
.rss-preview-content { min-height: 0; flex: 1 1 auto; overflow-y: auto; overscroll-behavior-y: contain; padding: var(--preview-padding); }
.rss-preview-empty { min-height: 0; height: auto; }
.rss-preview-toolbar { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.rss-preview-meta { justify-content: space-between; gap: 12px; color: #9097a3; font-size: 10px; flex: 1; }
.rss-preview-meta span { color: #d85221; font-weight: 800; }
.rss-preview-close { display: none; align-items: center; gap: 4px; border: 1px solid #e0e4ea; border-radius: 8px; padding: 6px 9px; background: white; color: #596274; font-size: 12px; cursor: pointer; }
.rss-preview h2 { margin: 17px 0 9px; font-size: 21px; line-height: 1.35; }
.rss-preview-author { margin: 0 0 24px; color: #858d9a; font-size: 11px; }
.rss-preview-summary { color: #545d6d; font-size: 13px; line-height: 1.8; white-space: pre-wrap; }
.rss-preview-html { color: #3d4656; font-size: 15px; line-height: 1.85; overflow-wrap: anywhere; }
.rss-preview-html :deep(p) { margin: 0 0 1em; }
.rss-preview-html :deep(h1),.rss-preview-html :deep(h2),.rss-preview-html :deep(h3),.rss-preview-html :deep(h4) { margin: 1.2em 0 .5em; line-height: 1.35; color: #1f2736; }
.rss-preview-html :deep(a) { color: #d44c19; }
.rss-preview-html :deep(img) { display: block; max-width: 100%; height: auto; margin: 12px 0; border-radius: 8px; }
.rss-preview-html :deep(blockquote) { margin: 0 0 1em; padding: 2px 0 2px 14px; border-left: 3px solid #f0b89e; color: #5b6474; }
.rss-preview-html :deep(pre),.rss-preview-html :deep(code) { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: .92em; }
.rss-preview-html :deep(pre) { overflow-x: auto; padding: 12px; border-radius: 8px; background: #f4f6f9; }
.rss-preview-html :deep(ul),.rss-preview-html :deep(ol) { margin: 0 0 1em; padding-left: 1.3em; }
.rss-preview-html :deep(table) { display: block; max-width: 100%; overflow-x: auto; border-collapse: collapse; margin: 0 0 1em; }
.rss-preview-html :deep(th),.rss-preview-html :deep(td) { border: 1px solid #e4e7ee; padding: 6px 8px; }
.rss-preview-html :deep(iframe),.rss-preview-html :deep(script) { display: none; }
.rss-preview-actions { flex: 0 0 auto; flex-wrap: wrap; gap: 7px; padding: 12px var(--preview-padding); border-top: 1px solid #e5e8ed; background: #fcfcfd; }
.rss-preview-actions a,.rss-preview-actions button { display: flex; align-items: center; gap: 6px; border: 1px solid #e0e4ea; border-radius: 8px; padding: 7px 9px; background: white; color: #596274; font-size: 11px; text-decoration: none; cursor: pointer; }
.rss-preview-actions button:disabled { cursor: default; opacity: .55; }
.rss-preview-actions a,.rss-preview-actions button.active { border-color: #f0b89e; color: #d44c19; }
.rss-source-workspace { display: flex; min-width: 0; min-height: 0; grid-column: 2 / -1; overflow: hidden; flex-direction: column; background: #f8f9fb; }.rss-source-workspace-head { display: flex; align-items: center; justify-content: space-between; min-height: 96px; flex: 0 0 auto; padding: 18px 24px; border-bottom: 1px solid #e4e7ec; background: white; }.rss-source-workspace-actions { display: flex; flex-wrap: wrap; gap: 8px; }.rss-source-workspace-head p { margin: 0; color: #e05a27; font-size: 9px; font-weight: 800; letter-spacing: .13em; }.rss-source-workspace-head h2 { margin: 4px 0 3px; color: #273044; font-size: 20px; }.rss-source-workspace-head span { color: #858d9b; font-size: 11px; }.rss-source-table { min-height: 0; flex: 1 1 auto; overflow-y: auto; padding: 18px; }.rss-category-panel { margin-bottom: 16px; border: 1px solid #e1e5eb; border-radius: 13px; padding: 16px; background: white; }.rss-category-panel-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 12px; }.rss-category-panel-head strong { display: block; color: #30394a; font-size: 14px; }.rss-category-panel-head span { display: block; margin-top: 4px; color: #858d9b; font-size: 12px; }.rss-category-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }.rss-category-card { display: flex; align-items: center; justify-content: space-between; gap: 10px; border: 1px solid #e7e9ee; border-radius: 10px; padding: 10px 12px; background: #fafbfc; }.rss-category-card strong { display: block; color: #30394a; font-size: 13px; }.rss-category-card span { color: #7b8493; font-size: 11px; }.rss-category-card-actions { display: flex; gap: 4px; }.rss-category-card-actions button { border: 0; border-radius: 7px; padding: 5px 7px; background: white; color: #687182; font-size: 11px; cursor: pointer; }.rss-category-card-actions button:disabled { opacity: .4; cursor: default; }.rss-category-card-actions button.danger { color: #c84e3a; }.rss-source-group-block { margin-bottom: 18px; }.rss-source-group-block h3 { display: flex; align-items: center; gap: 8px; margin: 0 0 10px; color: #3f4859; font-size: 13px; }.rss-source-group-block h3 small { border-radius: 999px; padding: 1px 7px; background: #eef0f4; color: #7a8290; font-size: 11px; font-weight: 700; }.rss-empty--compact { min-height: 260px; }.rss-source-card { display: grid; grid-template-columns: 42px minmax(0, 1fr) auto; align-items: center; gap: 14px; margin-bottom: 10px; border: 1px solid #e1e5eb; border-radius: 13px; padding: 16px; background: white; box-shadow: 0 3px 12px #25304a08; }.rss-source-card-icon { display: grid; width: 42px; height: 42px; place-items: center; border-radius: 11px; background: #27324a; color: white; font-size: 14px; font-weight: 800; }.rss-source-card-main { min-width: 0; }.rss-source-card-title { display: flex; align-items: center; gap: 7px; }.rss-source-card-title strong { color: #30394a; font-size: 14px; }.rss-source-card-title span { border-radius: 999px; padding: 2px 7px; font-size: 9px; font-weight: 700; }.rss-source-card-title .running { background: #e8f7ef; color: #18704a; }.rss-source-card-title .paused { background: #eef0f3; color: #6f7785; }.rss-source-card-title .error { background: #fff0ec; color: #bd432d; }.rss-source-card-main > a { display: block; margin-top: 5px; overflow: hidden; color: #8a92a0; font-size: 10px; text-decoration: none; text-overflow: ellipsis; white-space: nowrap; }.rss-source-card-meta { display: flex; flex-wrap: wrap; gap: 5px 14px; margin-top: 9px; color: #747d8c; font-size: 10px; }.rss-source-card-error { display: flex; align-items: center; gap: 5px; margin: 8px 0 0; color: #bd432d; font-size: 10px; }.rss-source-card-actions { display: grid; grid-template-columns: repeat(4, auto); gap: 5px; }.rss-source-card-actions button { display: flex; align-items: center; gap: 5px; border: 1px solid #e2e5ea; border-radius: 8px; padding: 7px 8px; background: #fafbfc; color: #687182; font-size: 10px; cursor: pointer; }.rss-source-card-actions button:hover { border-color: #efb398; color: #d44f1d; }.rss-source-card-actions button.danger { color: #c84e3a; }
.rss-dialog-backdrop { position: fixed; z-index: 50; inset: 0; display: grid; place-items: center; padding: 20px; background: #11182775; backdrop-filter: blur(3px); }.rss-dialog { width: min(530px, 100%); border-radius: 16px; padding: 23px; background: white; box-shadow: 0 24px 80px #11182742; }.rss-dialog-heading { display: flex; justify-content: space-between; margin-bottom: 20px; }.rss-dialog-heading p { margin: 0; color: #e85d24; font-size: 9px; font-weight: 800; letter-spacing: .14em; }.rss-dialog-heading h2 { margin: 4px 0 0; font-size: 21px; }.rss-dialog-heading button { border: 0; background: transparent; cursor: pointer; }.rss-dialog label { display: block; margin: 13px 0; }.rss-dialog label > span { display: block; margin-bottom: 6px; color: #626b7b; font-size: 11px; font-weight: 700; }.rss-dialog input,.rss-dialog select { width: 100%; border: 1px solid #dfe3e9; border-radius: 9px; padding: 10px 11px; outline: none; font-size: 12px; }.rss-dialog input:focus,.rss-dialog select:focus { border-color: #e88058; box-shadow: 0 0 0 3px #e85d2415; }.rss-discover-input { display: flex; gap: 7px; }.rss-discover-input button { flex: 0 0 auto; border: 1px solid #f0b397; border-radius: 9px; background: #fff5f0; color: #cc4d1c; font-size: 11px; cursor: pointer; }.rss-dialog-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }.rss-discovered { border-radius: 9px; padding: 9px; background: #f7f8fa; }.rss-discovered p { margin: 0 0 6px; color: #737c8c; font-size: 10px; }.rss-discovered button { display: grid; grid-template-columns: 18px 1fr; width: 100%; border: 0; padding: 7px; background: transparent; color: #3f4858; font-size: 11px; text-align: left; cursor: pointer; }.rss-discovered small { grid-column: 2; overflow: hidden; color: #969daa; text-overflow: ellipsis; white-space: nowrap; }.rss-dialog-error { margin: 8px 0; color: #c33f2e; font-size: 11px; }.rss-dialog-actions { justify-content: flex-end; gap: 8px; margin-top: 20px; }
/* Readable desktop type scale: body 14px, supporting text 12px, controls 13px. */
.rss-eyebrow { font-size: 11px; }
.rss-header p:not(.rss-eyebrow) { font-size: 15px; line-height: 1.55; }
.rss-updated { font-size: 12px; }
.rss-button { font-size: 13px; }
.rss-notice { font-size: 14px; line-height: 1.45; }
.rss-tabs button { font-size: 13px; }
.rss-tab-summary { font-size: 13px; }
.rss-search input,.rss-toolbar select { font-size: 14px; }
.rss-side-title { font-size: 12px; letter-spacing: .08em; }
.rss-view-button { font-size: 14px; }
.rss-view-button strong { font-size: 12px; }
.rss-side-heading > span { font-size: 12px; }
.rss-source-copy > span { font-size: 14px; }
.rss-source-copy small { font-size: 12px; line-height: 1.4; }
.rss-manage-button { font-size: 13px; }
.rss-list-heading h2 { font-size: 18px; }
.rss-list-heading span,.rss-loading { font-size: 13px; }
.rss-item-meta { font-size: 12px; }
.rss-item h3 { font-size: 16px; line-height: 1.45; }
.rss-item-main > p { font-size: 14px; line-height: 1.6; }
.rss-item-footer { font-size: 12px; }
.rss-empty h3 { font-size: 17px; }
.rss-empty p,.rss-empty-small { font-size: 13px; }
.rss-load-more { font-size: 13px; }
.rss-preview-meta { font-size: 12px; }
.rss-preview h2 { font-size: 23px; line-height: 1.42; }
.rss-preview-author { font-size: 13px; }
.rss-preview-summary,.rss-preview-html { font-size: 15px; line-height: 1.85; }
.rss-preview-actions a,.rss-preview-actions button { font-size: 13px; }
.rss-source-workspace-head p { font-size: 11px; }
.rss-source-workspace-head h2 { font-size: 22px; }
.rss-source-workspace-head span { font-size: 13px; }
.rss-source-card-title strong { font-size: 16px; }
.rss-source-card-title span { font-size: 11px; }
.rss-source-card-main > a { font-size: 12px; }
.rss-source-card-meta,.rss-source-card-error { font-size: 12px; line-height: 1.5; }
.rss-source-card-actions button { font-size: 12px; }
.rss-dialog-heading p { font-size: 11px; }
.rss-dialog-heading h2 { font-size: 23px; }
.rss-dialog label > span { font-size: 13px; }
.rss-dialog input,.rss-dialog select { font-size: 14px; }
.rss-discovered p,.rss-discovered button,.rss-dialog-error { font-size: 12px; }
.spinning { animation: rss-spin .8s linear infinite; }@keyframes rss-spin { to { transform: rotate(360deg); } }
@media (width > 1180px) and (height > 500px) {
  .rss-page { --chrome: calc(3.25rem + var(--audio-bar-space, 0px)); min-height: 360px; height: max(360px, calc(var(--visual-height, 100dvh) - var(--chrome))); }
  .rss-layout { min-height: 160px; }
}
@media (max-width: 1180px), (max-height: 500px) {
  .rss-layout { grid-template-columns: 210px minmax(380px, 1fr); }
  .rss-preview { display: none; }
  .rss-preview.rss-preview--open { display: flex; position: fixed; inset: 0 0 var(--audio-bar-space, 0px); z-index: 40; }
  .rss-preview-actions { padding-bottom: max(12px, env(safe-area-inset-bottom)); }
  .rss-preview-close { display: flex; }
}
@media (max-width: 760px) { .rss-preview { --preview-padding: 16px; } }
@media (max-width: 900px) { .rss-page { height: max(880px, calc(var(--visual-height, 100dvh) - 8.5rem)); } }
@media (max-width: 760px) { .rss-page { height: auto; min-height: max(880px, calc(var(--visual-height, 100dvh) - 8.5rem)); overflow: visible; padding: 0; }.rss-header { align-items: flex-start; flex-direction: column; }.rss-header-actions { flex-wrap: wrap; }.rss-updated { width: 100%; }.rss-toolbar { align-items: stretch; flex-direction: column; }.rss-tabs { align-self: flex-start; }.rss-search { width: 100%; padding: 8px 10px; }.rss-button--quiet { margin-left: 0; }.rss-layout { display: block; }.rss-sidebar { overflow: visible; border-right: 0; border-bottom: 1px solid #e7e9ee; }.rss-side-section:first-child { display: grid; grid-template-columns: repeat(2, 1fr); }.rss-side-title { grid-column: 1 / -1; }.rss-sources,.rss-manage-button,.rss-manage-panel { display: none; }.rss-list-panel,.rss-source-workspace { min-height: 650px; overflow: visible; border-right: 0; }.rss-items,.rss-source-table { max-height: max(520px, calc(var(--visual-height, 100dvh) - 20rem)); }.rss-source-workspace-head { align-items: flex-start; flex-direction: column; gap: 12px; }.rss-source-card { grid-template-columns: 38px minmax(0, 1fr); }.rss-source-card-icon { width: 38px; height: 38px; }.rss-source-card-actions { grid-column: 1 / -1; grid-template-columns: repeat(4, 1fr); }.rss-source-card-actions button { justify-content: center; }.rss-dialog-grid { grid-template-columns: 1fr; } }
</style>
