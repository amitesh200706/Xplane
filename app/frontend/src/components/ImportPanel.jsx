import { useRef, useState } from 'react'
import Icon from './Icon'

export default function ImportPanel({ busy, onImport, onChooseFolder }) {
  const file = useRef(null)
  const folder = useRef(null)
  const [dragging, setDragging] = useState(false)
  function choose(event, directory) {
    const files = Array.from(event.target.files)
    if (files.length) onImport(files, directory)
    event.target.value = ''
  }
  return <section className={'import panel' + (dragging ? ' dragging' : '')}
    onDragOver={event => { event.preventDefault(); setDragging(true) }}
    onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false) }}
    onDrop={event => {
      event.preventDefault()
      setDragging(false)
      const first = event.dataTransfer.files[0]
      if (first && !busy) onImport([first], false)
    }}>
    <div className="art" aria-hidden="true"><div className="sheet back" /><div className="sheet middle" /><div className="sheet front"><Icon name="code" size={27} /><i /><i /><i /></div></div>
    <h2>Import source code</h2>
    <p>Drop a source file here, or choose a folder to index.</p>
    <div className="actions">
      <button className="primary" disabled={busy} onClick={() => file.current.click()}><Icon name="upload" />Choose file</button>
      <button disabled={busy} onClick={() => window.showDirectoryPicker ? onChooseFolder() : folder.current.click()}><Icon name="folder" />Choose folder</button>
    </div>
    <input ref={file} type="file" hidden onChange={event => choose(event, false)} />
    <input ref={folder} type="file" webkitdirectory="" multiple hidden onChange={event => choose(event, true)} />
  </section>
}
