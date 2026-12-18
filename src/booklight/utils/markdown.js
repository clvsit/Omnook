const escapeHtml = (value) => String(value)
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;')
  .replaceAll("'", '&#39;')

const renderInline = (value) => {
  const code = []
  let output = escapeHtml(value).replace(/`([^`\n]+)`/g, (_match, content) => {
    const token = `\u0000CODE${code.length}\u0000`
    code.push(`<code>${content}</code>`)
    return token
  })
  output = output
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+|mailto:[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer noopener">$1</a>')
    .replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
    .replace(/__([^_\n]+)__/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
    .replace(/(^|[^_])_([^_\n]+)_/g, '$1<em>$2</em>')
    .replace(/~~([^~\n]+)~~/g, '<del>$1</del>')
  return output.replace(/\u0000CODE(\d+)\u0000/g, (_match, index) => code[Number(index)])
}

export function renderMarkdown(markdown = '') {
  const lines = String(markdown).replace(/\r\n?/g, '\n').split('\n')
  const html = []
  let list = ''
  let inCode = false
  let codeLines = []

  const closeList = () => {
    if (list) html.push(`</${list}>`)
    list = ''
  }

  for (const line of lines) {
    if (line.trim().startsWith('```')) {
      closeList()
      if (inCode) {
        html.push(`<pre><code>${escapeHtml(codeLines.join('\n'))}</code></pre>`)
        codeLines = []
        inCode = false
      } else {
        inCode = true
      }
      continue
    }
    if (inCode) {
      codeLines.push(line)
      continue
    }
    const heading = /^(#{1,6})\s+(.*)$/.exec(line)
    if (heading) {
      closeList()
      const level = heading[1].length
      html.push(`<h${level}>${renderInline(heading[2])}</h${level}>`)
      continue
    }
    const quote = /^>\s?(.*)$/.exec(line)
    if (quote) {
      closeList()
      html.push(`<blockquote>${renderInline(quote[1])}</blockquote>`)
      continue
    }
    const unordered = /^[-*]\s+(.*)$/.exec(line)
    const ordered = /^\d+\.\s+(.*)$/.exec(line)
    if (unordered || ordered) {
      const type = unordered ? 'ul' : 'ol'
      if (list !== type) {
        closeList()
        html.push(`<${type}>`)
        list = type
      }
      html.push(`<li>${renderInline((unordered || ordered)[1])}</li>`)
      continue
    }
    if (!line.trim()) {
      closeList()
      continue
    }
    closeList()
    html.push(`<p>${renderInline(line)}</p>`)
  }
  if (inCode) html.push(`<pre><code>${escapeHtml(codeLines.join('\n'))}</code></pre>`)
  closeList()
  return html.join('')
}

export function notesToMarkdown(bookTitle, notes) {
  const sections = [`# ${bookTitle || '读书笔记'}`, '', `导出时间：${new Date().toLocaleString()}`, '']
  for (const note of notes) {
    sections.push(`## ${note.title || '无标题笔记'}`, '')
    if (note.chapter_title) sections.push(`章节：${note.chapter_title}`, '')
    if (note.selected_text || note.paragraph_excerpt) {
      const quote = (note.selected_text || note.paragraph_excerpt).replace(/\r?\n/g, '\n> ')
      sections.push(`> ${quote}`, '')
    }
    sections.push(note.content, '', `更新时间：${new Date(note.updated_at).toLocaleString()}`, '', '---', '')
  }
  return sections.join('\n')
}

export function noteShareText(bookTitle, note) {
  const parts = [note.title || '无标题笔记']
  if (bookTitle || note.chapter_title) parts.push([bookTitle, note.chapter_title].filter(Boolean).join(' · '))
  if (note.selected_text) parts.push(`“${note.selected_text.slice(0, 240)}${note.selected_text.length > 240 ? '…' : ''}”`)
  parts.push(note.content)
  return parts.join('\n')
}
