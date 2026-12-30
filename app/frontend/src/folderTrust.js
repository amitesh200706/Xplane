export async function approvedFolderId(handle, ask) {
  const db = await new Promise((resolve, reject) => {
    const request = indexedDB.open('retrievr-folder-trust', 1)
    request.onupgradeneeded = () => request.result.createObjectStore('folders', { keyPath: 'id' })
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
  try {
    const saved = await new Promise((resolve, reject) => {
      const request = db.transaction('folders').objectStore('folders').getAll()
      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error)
    })
    for (const entry of saved) {
      if (await handle.isSameEntry(entry.handle)) return entry.id
    }
    if (!await ask(handle.name, true)) return null
    const id = crypto.randomUUID()
    await new Promise((resolve, reject) => {
      const tx = db.transaction('folders', 'readwrite')
      tx.objectStore('folders').add({ id, handle })
      tx.oncomplete = resolve
      tx.onabort = () => reject(tx.error)
    })
    return id
  } finally {
    db.close()
  }
}

export async function collectFiles(directory, files, prefix = '') {
  for await (const entry of directory.values()) {
    const path = prefix + entry.name
    if (entry.kind === 'directory') {
      if (!ignoredFolders.has(entry.name)) await collectFiles(entry, files, path + '/')
    } else {
      files.push({ file: await entry.getFile(), path })
    }
  }
}

export const ignoredFolders = new Set(['.git', 'node_modules', '.venv', 'venv', '__pycache__', 'dist'])
