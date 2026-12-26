// The explanation API uses one-based, inclusive line and column numbers.
export function readSelection(container, lines) {
  const selection = window.getSelection()
  if (!selection?.rangeCount || selection.isCollapsed) return null
  const range = selection.getRangeAt(0)
  function endpoint(node, offset) {
    const element = node.nodeType === Node.TEXT_NODE ? node.parentElement : node
    const line = element.closest('[data-line]')
    if (!line || !container.contains(line)) return null
    const prefix = document.createRange()
    prefix.selectNodeContents(line)
    prefix.setEnd(node, offset)
    return { row: Number(line.dataset.line), offset: prefix.toString().length }
  }
  const start = endpoint(range.startContainer, range.startOffset)
  const end = endpoint(range.endContainer, range.endOffset)
  if (!start || !end) return null
  const parts = lines.slice(start.row, end.row + 1)
  parts[parts.length - 1] = parts.at(-1).slice(0, end.offset)
  parts[0] = parts[0].slice(start.offset)
  const code = parts.join('\n')
  if (!code.trim()) return null
  const last = end.offset === 0 && end.row > start.row ? end.row - 1 : end.row
  return { code, startLine: start.row + 1, startColumn: start.offset + 1, endLine: last + 1,
    endColumn: end.offset || Math.max(1, lines[last].length) }
}
