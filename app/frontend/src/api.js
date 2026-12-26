import axios from 'axios'

const baseURL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')
const api = axios.create({ baseURL })
export const getProviders = () => api.get('/providers').then(result => result.data)
export const getProviderModels = provider =>
  api.get(`/providers/${encodeURIComponent(provider)}/models`).then(result => result.data)
export const saveProviderKey = (provider, apiKey) =>
  api.post(`/providers/${encodeURIComponent(provider)}/api-key`, { api_key: apiKey }).then(result => result.data)
export const explain = (selection, signal) => api.post('/response', selection, { signal }).then(result => result.data.explanation)

export function errorMessage(error) {
  const detail = error.response?.data?.detail
  return typeof detail === 'string' ? detail : error.message || 'Request failed'
}

const ignored = new Set(['.git', 'node_modules', '.venv', 'venv', '__pycache__', 'dist'])

export async function indexSources(files, directory, projectId, onIndexed) {
  const body = new FormData()
  body.append('project_id', projectId)
  if (!directory) {
    const file = files[0]
    body.append('file', file)
    const { data } = await api.post('/upload', body)
    onIndexed({ path: data.source_path, code: data.code, chunks: data.chunks_count })
    return
  }

  const sources = new Map()
  for (const file of files) {
    const parts = file.webkitRelativePath.split('/').slice(1)
    if (parts.slice(0, -1).some(part => ignored.has(part))) continue
    const path = parts.join('/') || file.name
    sources.set(path, file)
    body.append('files', file, path)
  }
  if (!sources.size) throw new Error('This folder contains no source files.')

  const response = await fetch(`${baseURL}/upload-directory?stream=true`, { method: 'POST', body })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(typeof data?.detail === 'string' ? data.detail : `Folder upload failed (${response.status}).`)
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let pending = ''
  let indexedCount = 0
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) throw new Error('The folder indexing connection ended early.')

      const lines = (pending + value).split('\n')
      pending = lines.pop()
      for (const line of lines) {
        const event = JSON.parse(line)
        if (event.error) throw new Error(event.error)
        if (event.status === 'processed') {
          if (!indexedCount) throw new Error('This folder contains no indexable Python files.')
          return
        }
        const path = event.source_path
        onIndexed({ path, file: sources.get(path), chunks: event.chunks_count })
        indexedCount++
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
