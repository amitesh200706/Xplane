import { useState } from 'react'
import Icon from './Icon'

function getFolder(folders, name) {
  if (!folders.has(name)) folders.set(name, { folders: new Map(), files: [] })
  return folders.get(name)
}

function FileTree({ folder, activeId, onOpen, disabled }) {
  const folders = [...folder.folders].sort(([a], [b]) => a.localeCompare(b))
  const files = [...folder.files].sort((a, b) => a.name.localeCompare(b.name))

  return <ul>
      {folders.map(([childName, child]) => <li key={childName}>
        <details>
          <summary><Icon name="folder" size={16} />{childName}</summary>
          <FileTree folder={child} activeId={activeId} onOpen={onOpen} disabled={disabled} />
        </details>
      </li>)}
      {files.map(({ name, source }) => <li key={source.id}>
        <button aria-current={activeId === source.id ? 'true' : undefined} disabled={disabled} onClick={() => onOpen(source)}>
          <Icon name="file" size={16} /><span>{name}</span>
        </button>
      </li>)}
  </ul>
}

export default function FileSidebar({ sources, activeId, onOpen, history, historyError, expandedProject, onToggleProject, onNewProject, onDeleteProject, opening, disabled }) {
  const [menuProject, setMenuProject] = useState(null)
  const groups = new Map()
  const projects = new Map((history ?? []).map(project => [project.id, project]))
  for (const source of sources) {
    const parts = source.path.split('/')
    const name = parts.pop()
    let folder = getFolder(groups, source.projectId)
    if (!projects.has(source.projectId)) {
      projects.set(source.projectId, { id: source.projectId, name: source.folder || source.path })
    }
    const project = projects.get(source.projectId)
    if (project.count == null) project.liveCount = (project.liveCount ?? 0) + 1
    for (const part of parts) folder = getFolder(folder.folders, part)
    folder.files.push({ name, source })
  }

  return <aside className="panel library" aria-labelledby="project-history">
    <div className="library-heading">
      <h2 id="project-history"><Icon name="folder" />Indexed projects</h2>
      <button aria-label="New project" title="New project" onClick={onNewProject} disabled={disabled}>
        <Icon name="plus" size={16} />
      </button>
    </div>
    {historyError && <p className="empty" role="alert">{historyError}</p>}
    {!history && !historyError && <p className="empty" role="status">Loading projects…</p>}
    {history && projects.size === 0 && <p className="empty">No saved projects yet.</p>}
    {projects.size > 0 && <ul className="project-history">
      {[...projects.values()].map(project => {
        const expanded = expandedProject === project.id
        const treeId = `project-files-${project.id}`
        const folder = groups.get(project.id)
        const count = project.count ?? project.liveCount
        return <li key={project.id}>
          <div className="project-row">
            <button title={project.id} disabled={disabled} aria-expanded={expanded} aria-controls={treeId}
              onClick={() => onToggleProject(project.id)}>
              <span>{expanded ? '▾' : '▸'} {project.name}</span>
              <small>{count} {count === 1 ? 'file' : 'files'}</small>
            </button>
            <div className="project-actions" onBlur={event => {
              if (!event.currentTarget.contains(event.relatedTarget)) setMenuProject(null)
            }} onKeyDown={event => {
              if (event.key === 'Escape' && menuProject === project.id) {
                event.currentTarget.querySelector('button').focus()
                setMenuProject(null)
              }
            }}>
              <button aria-label={`Options for ${project.name}`} title="Project options" disabled={disabled}
                aria-expanded={menuProject === project.id}
                onClick={() => setMenuProject(menuProject === project.id ? null : project.id)}>
                <Icon name="more" size={16} />
              </button>
              {menuProject === project.id && <div className="project-actions-popup">
                <button disabled={disabled} onClick={event => {
                  event.currentTarget.closest('.project-actions').querySelector('button').focus()
                  setMenuProject(null)
                  onDeleteProject(project, count)
                }}>Delete indexed project</button>
              </div>}
            </div>
          </div>
          <div id={treeId} className="file-groups" hidden={!expanded}>
            {expanded && (opening ? <p role="status">Loading files…</p>
              : folder && <FileTree folder={folder} activeId={activeId} onOpen={onOpen} disabled={disabled} />)}
          </div>
        </li>
      })}
    </ul>}
  </aside>
}
