import { useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import ReactMarkdown from 'react-markdown'
import { explain, errorMessage } from '../api'
import { tokenizeLine } from '../highlight'
import { readSelection } from '../selection'

export default function Reader({ source, ...props }) {
  const [index, setIndex] = useState(0)
  if (!source.excerpts) return <CodeReader source={source} {...props} />
  const excerpt = source.excerpts[index]
  return <>
    <label>Saved excerpt <select value={index} onChange={event => setIndex(Number(event.target.value))}>
      {source.excerpts.map((part, i) => <option key={i} value={i}>Line {part.line}</option>)}
    </select></label>
    <CodeReader key={index} source={{ ...source, code: excerpt.code }} firstLine={excerpt.line} {...props} />
  </>
}

function CodeReader({ source, projectId, model, explanationTarget, onClose, firstLine = 1 }) {
  const lines = useMemo(() => source.code.split(/\r?\n/), [source.code])
  const tokens = useMemo(() => lines.map(tokenizeLine), [lines])
  const [query, setQuery] = useState('')
  const [wrap, setWrap] = useState(true)
  const [size, setSize] = useState(14)
  const [selection, setSelection] = useState(null)
  const [answer, setAnswer] = useState('')
  const [error, setError] = useState('')
  const [copyError, setCopyError] = useState('')
  const [pending, setPending] = useState(false)
  const [copied, setCopied] = useState(false)
  const request = useRef(null)
  useEffect(() => () => request.current?.abort(), [])

  function capture(event) {
    const next = readSelection(event.currentTarget, lines)
    if (next) {
      next.startLine += firstLine - 1
      next.endLine += firstLine - 1
    }
    if (JSON.stringify(next) === JSON.stringify(selection)) return
    request.current?.abort()
    setPending(false)
    setSelection(next)
    setAnswer('')
    setError('')
  }

  async function explainCode() {
    if (!selection || !model) return
    const controller = new AbortController()
    request.current = controller
    setPending(true)
    setError('')
    try {
      const result = await explain({
        ...selection, project_id: projectId, source_path: source.path, model,
      }, controller.signal)
      if (!controller.signal.aborted) setAnswer(result)
    } catch (err) { if (!controller.signal.aborted) setError(errorMessage(err)) }
    finally { if (!controller.signal.aborted) setPending(false) }
  }

  async function copy() {
    setCopyError('')
    try { await navigator.clipboard.writeText(source.code); setCopied(true) }
    catch { setCopyError('Clipboard access is unavailable. Select the code to copy it manually.') }
  }

  return <section className="panel reader">
    <div className="reader-head"><div><h2>{source.path}</h2><small>{lines.length} lines {source.chunks != null && '· ' + source.chunks + ' chunks'}</small></div><button onClick={onClose}>Import sources</button></div>
    <div className="tools"><input aria-label="Find in file" type="search" placeholder="Find in file…" value={query} onChange={e => setQuery(e.target.value)} />
      <button aria-pressed={wrap} onClick={() => setWrap(!wrap)}>Wrap</button>
      <button aria-label="Decrease font size" disabled={size <= 10} onClick={() => setSize(size - 1)}>A−</button>
      <button aria-label="Increase font size" disabled={size >= 24} onClick={() => setSize(size + 1)}>A+</button>
      <button onClick={copy}>{copied ? 'Copied' : 'Copy all'}</button>
    </div>
    <div className={'code' + (wrap ? ' wrap' : '')} tabIndex={0} aria-label="Source code" onMouseUp={capture} onTouchEnd={capture} onKeyUp={capture} style={{ fontSize: size }}>
      {lines.map((line, i) => <div className={'line' + (query && line.toLowerCase().includes(query.toLowerCase()) ? ' match' : '')} key={i}>
        <span aria-hidden="true" className="number">{i + firstLine}</span><code data-line={i}>{tokens[i].map((token, j) => <span key={j} className={token.cls}>{token.text}</span>)}</code>
      </div>)}
    </div>
    <div className="explain"><p>{selection ? 'Selected lines ' + selection.startLine + '–' + selection.endLine : 'Select code to get an explanation.'}</p>
      {pending ? <button onClick={() => { request.current?.abort(); setPending(false) }}>Cancel explanation</button> :
      <button className="primary" disabled={!selection || !model} onClick={explainCode}>Explain code</button>}
    </div>
    {copyError && <p role="alert" className="error">{copyError}</p>}
    {explanationTarget && createPortal(<>
      {pending && <p>Generating explanation…</p>}
      {error && <p role="alert" className="error">{error}</p>}
      {answer && <article><ReactMarkdown>{answer}</ReactMarkdown></article>}
      {!pending && !error && !answer && <p>{model ? 'Explanations will appear here.' : 'Choose a model below to explain code.'}</p>}
    </>, explanationTarget)}
  </section>
}
