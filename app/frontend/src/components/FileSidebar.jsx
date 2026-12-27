import Icon from './Icon'

function getFolder(folders, name) {
  if (!folders.has(name)) folders.set(name, { folders: new Map(), files: [] })
  return folders.get(name)
}

function FileFolder({ name, folder, activeId, onOpen, initiallyOpen = false }) {
  const folders = [...folder.folders].sort(([a], [b]) => a.localeCompare(b))
  const files = [...folder.files].sort((a, b) => a.name.localeCompare(b.name))

  return <details open={initiallyOpen}>
    <summary><Icon name="folder" size={16} />{name}</summary>
    <ul>
      {folders.map(([childName, child]) => <li key={childName}>
        <FileFolder name={childName} folder={child} activeId={activeId} onOpen={onOpen} />
      </li>)}
      {files.map(({ name, source }) => <li key={source.id}>
        <button aria-current={activeId === source.id ? 'true' : undefined} onClick={() => onOpen(source)}>
          <Icon name="file" size={16} /><span>{name}</span>
        </button>
      </li>)}
    </ul>
  </details>
}

export default function FileSidebar({ sources, activeId, onOpen }) {
  const groups = new Map()
  for (const source of sources) {
    const parts = source.path.split('/')
    const name = parts.pop()
    let folder = getFolder(groups, source.folder)
    for (const part of parts) folder = getFolder(folder.folders, part)
    folder.files.push({ name, source })
  }

  return <aside className="panel library" aria-labelledby="project-files">
    <h2 id="project-files"><Icon name="folder" />Project files <span className="count">{sources.length}</span></h2>
    {groups.size ? <div className="file-groups">
      {[...groups].sort(([a], [b]) => a.localeCompare(b)).map(([name, folder]) =>
        <FileFolder key={name} name={name || 'Current project'} folder={folder} activeId={activeId} onOpen={onOpen} initiallyOpen />
      )}
    </div> : <p className="empty">No files indexed yet.</p>}
  </aside>
}
