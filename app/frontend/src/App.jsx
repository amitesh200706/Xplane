import { useEffect, useRef, useState } from 'react'
import { errorMessage, indexSources } from './api'
import Icon from './components/Icon'
import FileSidebar from './components/FileSidebar'
import ImportPanel from './components/ImportPanel'
import ProjectPanel from './components/ProjectPanel'
import Reader from './components/Reader'

function projectId() {
  const id = sessionStorage.getItem('retrievr-project') || crypto.randomUUID()
  sessionStorage.setItem('retrievr-project', id)
  return id
}

export default function App() {
  const [id, setId] = useState(projectId)
  const [sources, setSources] = useState([])
  const [active, setActive] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [explanationTarget, setExplanationTarget] = useState(null)
  const [model, setModel] = useState(() => localStorage.getItem('retrievr-model')?.trim() || '')
  const [theme, setTheme] = useState(() => localStorage.getItem('retrievr-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'))
  const readVersion = useRef(0)
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('retrievr-theme', theme)
  }, [theme])

  async function importFiles(files, directory) {
    setBusy(true)
    setError('')
    try {
      const folder = directory ? files[0].webkitRelativePath.split('/')[0] : ''
      let scopeId = id
      if (folder) {
        const projects = new Map(JSON.parse(sessionStorage.getItem('retrievr-folder-projects') || '[]'))
        scopeId = projects.get(folder) ?? crypto.randomUUID()
        projects.set(folder, scopeId)
        sessionStorage.setItem('retrievr-folder-projects', JSON.stringify([...projects]))
      }
      await indexSources(files, directory, scopeId, indexed => {
        const source = { ...indexed, folder, id: `${scopeId}/${indexed.path}`, projectId: scopeId }
        setSources(previous => {
          const entries = new Map(previous.map(item => [item.id, item]))
          entries.set(source.id, source)
          return [...entries.values()]
        })
        if (!directory) {
          readVersion.current++
          setActive(source)
        }
      })
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function open(source) {
    const version = ++readVersion.current
    try {
      const code = source.code ?? await source.file.text()
      if (version === readVersion.current) { setActive({ ...source, code }); setError('') }
    } catch (err) { if (version === readVersion.current) setError(errorMessage(err)) }
  }

  function newProject() {
    readVersion.current++
    sessionStorage.removeItem('retrievr-project')
    setId(projectId())
    sessionStorage.removeItem('retrievr-folder-projects')
    setSources([])
    setActive(null)
    setError('')
  }

  return <>
    <header><div className="bar">
      <div className="brand"><span className="logo"><Icon name="layers" size={22} /></span>Retrievr<span className="divider">/</span><span className="crumb">Workspace</span></div>
      <div className="actions"><button className="theme" aria-label="Toggle color theme" onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}><Icon name={theme === 'light' ? 'moon' : 'sun'} /></button><button disabled={busy} onClick={newProject}><Icon name="plus" />New project</button></div>
    </div></header>
    <main>
      <div className="intro"><div className="eyebrow"><i />DEVELOPER WORKSPACE</div><h1>Code workspace</h1><p>Index your source files and explore how the code works.</p></div>
      {error && <p className="error" role="alert">{error}</p>}
      {busy && <p role="status">Indexing source code…</p>}
      <div className="layout">
        <FileSidebar sources={sources} activeId={active?.id} onOpen={open} />
        <div className="workspace">
          {active ? <Reader key={active.id} source={active} projectId={active.projectId} model={model} explanationTarget={explanationTarget} onClose={() => setActive(null)} /> : <ImportPanel busy={busy} onImport={importFiles} />}
        </div>
        <aside className="panel explanation-sidebar" aria-labelledby="explanation-heading">
          <h2 id="explanation-heading">Explanation</h2>
          <div className="explanation-body" aria-live="polite" ref={setExplanationTarget}>
            {!active && <p>Open a file to explain its code.</p>}
          </div>
          <ProjectPanel sources={sources} model={model} onModel={value => { localStorage.setItem('retrievr-model', value); setModel(value) }} />
        </aside>
      </div>
    </main>
  </>
}
