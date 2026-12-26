import axios from 'axios'

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000' })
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

export async function indexSources(files, directory, projectId) {
  const body = new FormData()
  body.append('project_id', projectId)
  if (!directory) {
    const file = files[0]
    body.append('file', file)
    const { data } = await api.post('/upload', body)
    return [{ path: data.source_path, code: data.code, chunks: data.chunks_count }]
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
  const { data } = await api.post('/upload-directory', body)
  return data.files.map(path => ({ path, file: sources.get(path) }))
}
