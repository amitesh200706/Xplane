import { useEffect, useRef, useState } from 'react'
import { deleteIndexedProject, errorMessage, getIndexedProject, getIndexedSource, indexSources, listIndexedProjects } from './api'
import Icon from './components/Icon'
import FileSidebar from './components/FileSidebar'
import ImportPanel from './components/ImportPanel'
import ProjectPanel from './components/ProjectPanel'
import Reader from './components/Reader'
import { approvedFolderId, collectFiles } from './folderTrust'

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
  const [history, setHistory] = useState(null)
  const [historyError, setHistoryError] = useState('')
  const [catalogVersion, setCatalogVersion] = useState(0)
  const [opening, setOpening] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [expandedProject, setExpandedProject] = useState(null)
  const [error, setError] = useState('')
  const [explanationTarget, setExplanationTarget] = useState(null)
  const [model, setModel] = useState(() => localStorage.getItem('retrievr-model')?.trim() || '')
  const [theme, setTheme] = useState(() => localStorage.getItem('retrievr-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'))
  const readVersion = useRef(0)
  const dialog = useRef(null)
  const decision = useRef(null)
  const [folderToApprove, setFolderToApprove] = useState('')
  function ask(name) {
    return new Promise(resolve => {
      decision.current = resolve
      setFolderToApprove(name)
      dialog.current.returnValue = 'cancel'
      dialog.current.showModal()
    })
  }
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('retrievr-theme', theme)
  }, [theme])

  useEffect(() => {
    let active = true
    listIndexedProjects()
      .then(projects => { if (active) { setHistory(projects); setHistoryError('') } })
      .catch(err => { if (active) setHistoryError(errorMessage(err)) })
    return () => { active = false }
  }, [catalogVersion])

  async function importFiles(files, directory, pickHandle = false) {
    setBusy(true)
    setError('')
    try {
      let scopeId = id
      let folder = ''
      if (pickHandle) {
        const handle = await window.showDirectoryPicker()
        folder = handle.name
        const folderId = await approvedFolderId(handle, ask)
        if (!folderId) return
        const projects = new Map(JSON.parse(sessionStorage.getItem('retrievr-folder-projects') || '[]'))
        scopeId = projects.get(folderId) ?? crypto.randomUUID()
        projects.set(folderId, scopeId)
        sessionStorage.setItem('retrievr-folder-projects', JSON.stringify([...projects]))
        await collectFiles(handle, files)
      } else if (directory) {
        folder = files[0].webkitRelativePath.split('/')[0]
        scopeId = crypto.randomUUID()
        files = files.map(file => ({ file, path: file.webkitRelativePath.split('/').slice(1).join('/') }))
      }
      await indexSources(files, directory, scopeId, indexed => {
        const source = { ...indexed, folder, id: `${scopeId}/${indexed.path}`, projectId: scopeId }
        setExpandedProject(scopeId)
        setSources(previous => {
          const entries = new Map(previous.map(item => [item.id, item]))
          entries.set(source.id, source)
          return [...entries.values()]
        })
        if (!directory) {
          readVersion.current++
          setActive(source)
        }
      }, folder)
    } catch (err) { if (err.name !== 'AbortError') setError(errorMessage(err)) }
    finally {
      setBusy(false)
      setCatalogVersion(version => version + 1)
    }
  }

  async function open(source) {
    const version = ++readVersion.current
    try {
      const content = source.saved ? await getIndexedSource(source.projectId, source.path)
        : { code: source.code ?? await source.file.text() }
      if (version === readVersion.current) { setActive({ ...source, ...content }); setError('') }
    } catch (err) { if (version === readVersion.current) setError(errorMessage(err)) }
  }

  async function toggleProject(projectId) {
    if (projectId === expandedProject) {
      setExpandedProject(null)
      return
    }
    setExpandedProject(projectId)
    setOpening(true)
    setError('')
    try {
      const project = await getIndexedProject(projectId)
      readVersion.current++
      setId(project.id)
      sessionStorage.setItem('retrievr-project', project.id)
      const files = project.files.map(file => ({
        ...file, saved: true, folder: project.name, id: `${project.id}/${file.path}`, projectId: project.id,
      }))
      setActive(null)
      setSources(files)
    } catch (err) {
      setExpandedProject(null)
      setError(errorMessage(err))
    }
    finally { setOpening(false) }
  }

  async function removeProject(project, count) {
    const files = `${count} ${count === 1 ? 'file' : 'files'}`
    if (!window.confirm(`Delete “${project.name}” (${files}) from Retrievr? Your original files will stay on disk.`)) return
    setDeleting(true)
    setError('')
    readVersion.current++
    try {
      await deleteIndexedProject(project.id)
      setHistory(previous => previous?.filter(item => item.id !== project.id) ?? null)
      setSources(previous => previous.filter(source => source.projectId !== project.id))
      setActive(previous => previous?.projectId === project.id ? null : previous)
      setExpandedProject(previous => previous === project.id ? null : previous)
      if (id === project.id) {
        sessionStorage.removeItem('retrievr-project')
        setId(projectId())
      }
      const folders = JSON.parse(sessionStorage.getItem('retrievr-folder-projects') || '[]')
      sessionStorage.setItem('retrievr-folder-projects', JSON.stringify(folders.filter(([, key]) => key !== project.id)))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setDeleting(false)
      setCatalogVersion(version => version + 1)
    }
  }

  function newProject() {
    readVersion.current++
    sessionStorage.removeItem('retrievr-project')
    setId(projectId())
    sessionStorage.removeItem('retrievr-folder-projects')
    setExpandedProject(null)
    setSources([])
    setActive(null)
    setError('')
  }

  return <>
    <dialog ref={dialog} aria-labelledby="folder-trust-title" onClose={() => {
      decision.current?.(dialog.current.returnValue === 'allow')
      decision.current = null
      setFolderToApprove('')
    }}>
      <h2 id="folder-trust-title">Trust “{folderToApprove}”?</h2>
      <p>Allow Retrievr to upload and index files from this folder?</p>
      <p>This browser will remember your approval for this folder.</p>
      <form method="dialog" className="actions">
        <button value="cancel" autoFocus>Cancel</button><button className="primary" value="allow">Allow</button>
      </form>
    </dialog>
    <header><div className="bar">
      <div className="brand"><span className="logo"><Icon name="layers" size={22} /></span>Retrievr<span className="divider">/</span><span className="crumb">Workspace</span></div>
      <button className="theme" aria-label="Toggle color theme" onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}><Icon name={theme === 'light' ? 'moon' : 'sun'} /></button>
    </div></header>
    <main>
      <div className="intro"><div className="eyebrow"><i />DEVELOPER WORKSPACE</div><h1>Code workspace</h1><p>Index your source files and explore how the code works.</p></div>
      {error && <p className="error" role="alert">{error}</p>}
      {busy && <p role="status">Indexing source code…</p>}
      <div className="layout">
        <FileSidebar sources={sources} activeId={active?.id} onOpen={open}
          history={history} historyError={historyError} expandedProject={expandedProject}
          onToggleProject={toggleProject} onNewProject={newProject} onDeleteProject={removeProject}
          opening={opening} disabled={busy || opening || deleting} />
        <div className="workspace">
          {active ? <Reader key={active.id} source={active} projectId={active.projectId} model={model} explanationTarget={explanationTarget} onClose={() => setActive(null)} /> : <ImportPanel busy={busy || opening || deleting} onImport={importFiles} onChooseFolder={() => importFiles([], true, true)} />}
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
