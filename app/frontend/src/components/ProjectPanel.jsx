import { useEffect, useState } from 'react'
import { errorMessage, getProviderModels, getProviders, saveProviderKey } from '../api'
import Icon from './Icon'

export default function ProjectPanel({ model, onModel, sources }) {
  const [providers, setProviders] = useState([])
  const [provider, setProvider] = useState(() =>
    localStorage.getItem('retrievr-provider') ?? (model.includes('/') ? model.split('/')[0] : '')
  )
  const [catalog, setCatalog] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [editingKey, setEditingKey] = useState(false)
  const selectedProvider = providers.includes(provider) ? provider : ''

  useEffect(() => {
    let active = true
    getProviders().then(data => { if (active) setProviders(data.providers) })
      .catch(err => { if (active) setError(errorMessage(err)) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!selectedProvider) return
    let active = true
    localStorage.setItem('retrievr-provider', selectedProvider)
    setBusy(true)
    getProviderModels(selectedProvider)
      .then(data => { if (active) setCatalog(data) })
      .catch(err => { if (active) setError(errorMessage(err)) })
      .finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [selectedProvider])

  function selectProvider(value) {
    setProvider(value)
    setCatalog(null)
    setError('')
    setEditingKey(false)
    if (!value) localStorage.setItem('retrievr-provider', '')
  }

  async function submitKey(event) {
    event.preventDefault()
    const apiKey = new FormData(event.currentTarget).get('api_key').trim()
    setBusy(true)
    setError('')
    try {
      setCatalog(await saveProviderKey(provider, apiKey))
      setEditingKey(false)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const models = catalog?.models ?? []
  const canEditKey = selectedProvider && selectedProvider !== 'ollama'
  const showKeyForm = canEditKey && (catalog?.requires_api_key || editingKey)
  return <section className="details" aria-labelledby="project-details-heading">
    <h3 id="project-details-heading"><Icon name="sliders" />Project details</h3>
    <dl><div><dt>Indexed files</dt><dd>{sources.length}</dd></div><div><dt>Project scope</dt><dd>Current session</dd></div></dl>
    <label htmlFor="provider">Model provider</label>
    <select id="provider" value={selectedProvider} disabled={busy} onChange={event => selectProvider(event.target.value)}>
      <option value="">Choose a provider</option>
      {providers.map(item => <option key={item}>{item}</option>)}
    </select>
    {canEditKey && !showKeyForm && <button type="button" disabled={busy} onClick={() => setEditingKey(true)}>
      Change API key
    </button>}
    {showKeyForm && <form onSubmit={submitKey}>
      <label htmlFor="provider-api-key">API key for {provider}</label>
      <input id="provider-api-key" name="api_key" type="password" required disabled={busy} />
      <button type="submit" disabled={busy}>Save API key</button>
      {editingKey && <button type="button" disabled={busy} onClick={() => setEditingKey(false)}>Cancel</button>}
    </form>}
    {busy && <small role="status">Loading models…</small>}
    {error && <small role="alert">{error}</small>}
    {catalog && !catalog.requires_api_key && !models.length && <small>No chat models found for {provider}.</small>}
    <label htmlFor="model">Explanation model</label>
    <select id="model" value={model} disabled={busy} required onChange={event => onModel(event.target.value)}>
      <option value="" disabled>Choose a model</option>
      {model && !models.includes(model) && <option value={model}>{model} (current)</option>}
      {models.map(item => <option key={item}>{item}</option>)}
    </select>
  </section>
}
