import { createRouter, createWebHistory } from 'vue-router'
import LibraryView from './views/LibraryView.vue'
import BookView from './views/BookView.vue'
import ReaderView from './views/ReaderView.vue'
import AchievementsView from './views/AchievementsView.vue'
import { reportEvent } from './services/monitoring'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', name: 'library', component: LibraryView },
    { path: '/book/:id', name: 'book', component: BookView },
    { path: '/read/:id', name: 'reader', component: ReaderView },
    { path: '/achievements', name: 'achievements', component: AchievementsView },
  ],
})

router.afterEach((to) => reportEvent('page_view', { name: to.name, path: to.path }))

export default router
