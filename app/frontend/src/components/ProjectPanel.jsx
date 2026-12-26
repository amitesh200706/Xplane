import { useEffect, useState } from 'react'
import { errorMessage, getProviderModels, getProviders, saveProviderKey } from '../api'
import Icon from './Icon'

export default function ProjectPanel({ model, onModel, sources }) {
  const [providers, setProviders] = useState([])
  const [provider, setProvider] = useState('')
  const [catalog, setCatalog] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getProviders().then(data => { if (active) setProviders(data.providers) })
      .catch(err => { if (active) setError(errorMessage(err)) })
    return () => { active = false }
  }, [])

  async function selectProvider(value) {
    setProvider(value)
    setCatalog(null)
    setError('')
    if (!value) return

    setBusy(true)
    try {
      setCatalog(await getProviderModels(value))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function submitKey(event) {
    event.preventDefault()
    const apiKey = new FormData(event.currentTarget).get('api_key').trim()
    setBusy(true)
    setError('')
    try {
      setCatalog(await saveProviderKey(provider, apiKey))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const models = catalog?.models ?? []
  return <aside className="panel details">
    <h2><Icon name="sliders" />Project details</h2>
    <label htmlFor="provider">Model provider</label>
    <select id="provider" value={provider} disabled={busy} onChange={event => selectProvider(event.target.value)}>
      <option value="">Choose a provider</option>
      {providers.map(item => <option key={item}>{item}</option>)}
    </select>
    {catalog?.requires_api_key && <form onSubmit={submitKey}>
      <label htmlFor="provider-api-key">API key for {provider}</label>
      <input id="provider-api-key" name="api_key" type="password" required disabled={busy} />
      <button type="submit" disabled={busy}>Save API key</button>
    </form>}
    {busy && <small role="status">Loading models…</small>}
    {error && <small role="alert">{error}</small>}
    {catalog && !catalog.requires_api_key && !models.length && <small>No chat models found for {provider}.</small>}
    <label htmlFor="model">Explanation model</label>
    <select id="model" value={model} disabled={busy} onChange={event => onModel(event.target.value)}>
      <option value="">Server default</option>
      {model && !models.includes(model) && <option value={model}>{model} (current)</option>}
      {models.map(item => <option key={item}>{item}</option>)}
    </select>
    <dl><div><dt>Indexed files</dt><dd>{sources.length}</dd></div><div><dt>Project scope</dt><dd>Current session</dd></div></dl>
  </aside>
}
