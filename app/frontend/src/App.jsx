import { useEffect, useRef, useState } from 'react'
import { errorMessage, indexSources } from './api'
import Icon from './components/Icon'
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
  const [model, setModel] = useState(() => localStorage.getItem('retrievr-model') || '')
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
      await indexSources(files, directory, id, source => {
        setSources(previous => {
          const entries = new Map(previous.map(item => [item.path, item]))
          entries.set(source.path, source)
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
      <div className="layout"><div className="workspace">
        {active ? <Reader key={active.path} source={active} projectId={id} model={model} onClose={() => setActive(null)} /> : <ImportPanel busy={busy} onImport={importFiles} />}
        <section className="panel library"><h2><Icon name="folder" />Indexed files <span className="count">{sources.length}</span></h2>
          {sources.length ? <ul>{sources.map(source => <li key={source.path}><button onClick={() => open(source)}><Icon name="file" /><span>{source.path}</span><Icon name="arrow" /></button></li>)}</ul> :
          <div className="empty"><span className="file-icon"><Icon name="file" /></span><div><strong>No files indexed yet</strong><p>Your imported files will appear here.</p></div></div>}
        </section>
      </div>
      <ProjectPanel sources={sources} model={model} onModel={value => { localStorage.setItem('retrievr-model', value); setModel(value) }} />
      </div>
    </main>
  </>
}
