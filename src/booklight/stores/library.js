import { defineStore } from 'pinia'
import {
  batchBooks, createShelf, deleteBook, deleteShelf, getBooks, getRecentBooks, getShelves, reprocessBook, reprocessBooks, updateBook,
} from '../services/library'

export const useLibraryStore = defineStore('library', {
  state: () => ({
    books: [],
    recentBooks: [],
    total: 0,
    categories: [],
    shelves: [],
    loading: false,
    error: '',
    selected: [],
    filters: { query: '', category: '', shelf_id: '', status: '', kind: '', reading_status: '', favorite: false, sort: 'recent', order: 'desc' },
  }),
  getters: {
    readingCount: (state) => state.books.filter((book) => book.reading_status === 'reading').length,
  },
  actions: {
    async loadBooks(silent = false) {
      const revision = this._loadRevision = (this._loadRevision || 0) + 1
      if (!silent) this.loading = true
      this.error = ''
      try {
        const result = await getBooks(this.filters)
        if (revision !== this._loadRevision) return
        this.books = result.items || []
        this.total = result.total || 0
        this.categories = result.categories || []
      } catch (cause) {
        if (revision === this._loadRevision) this.error = cause.message
      } finally {
        if (revision === this._loadRevision) this.loading = false
      }
    },
    async loadShelves() {
      this.shelves = await getShelves()
    },
    async loadRecentBooks() {
      const result = await getRecentBooks()
      this.recentBooks = result.items
    },
    async saveBook(id, data) {
      const updated = await updateBook(id, data)
      this.books = this.books.map((book) => (book.id === id ? { ...book, ...updated } : book))
      this.recentBooks = this.recentBooks.map((book) => (book.id === id ? { ...book, ...updated } : book))
      return updated
    },
    async removeBook(id) {
      await deleteBook(id)
      this.books = this.books.filter((book) => book.id !== id)
      this.recentBooks = this.recentBooks.filter((book) => book.id !== id)
      this.selected = this.selected.filter((item) => item !== id)
    },
    async retryBook(id) {
      await reprocessBook(id)
      await this.loadBooks()
    },
    async reprocessEpubs(bookIds) {
      const result = await reprocessBooks(bookIds)
      await this.loadBooks()
      return result
    },
    async addShelf(data) {
      await createShelf(data)
      await this.loadShelves()
    },
    async removeShelf(id) {
      await deleteShelf(id)
      await this.loadShelves()
    },
    async runBatch(action, shelfId) {
      const result = await batchBooks({ action, book_ids: this.selected, shelf_id: shelfId })
      if (action === 'delete') this.recentBooks = this.recentBooks.filter((book) => !this.selected.includes(book.id))
      this.selected = []
      await Promise.all([this.loadBooks(), this.loadShelves()])
      return result
    },
    toggleSelected(id) {
      this.selected = this.selected.includes(id)
        ? this.selected.filter((item) => item !== id)
        : [...this.selected, id]
    },
    clearSelected() {
      this.selected = []
    },
  },
})
