import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

const auth = (token) => ({
  headers: {
    Authorization: `Bearer ${token}`,
  },
})

export async function getHealth() {
  const response = await api.get('/health')
  return response.data
}

export async function getIncidents(token) {
  const response = await api.get(
    '/incidents',
    auth(token),
  )
  return response.data
}

export async function getIncident(id, token) {
  const response = await api.get(
    `/incidents/${id}`,
    auth(token),
  )
  return response.data
}

export async function getRemediations(token) {
  const response = await api.get(
    '/remediations',
    auth(token),
  )
  return response.data
}

export async function createRemediation(payload, token) {
  const response = await api.post(
    '/remediations',
    payload,
    auth(token),
  )
  return response.data
}

export async function decideRemediation(id, payload, token) {
  const response = await api.post(
    `/remediations/${id}/decision`,
    payload,
    auth(token),
  )
  return response.data
}

export async function executeRemediation(id, token) {
  const response = await api.post(
    `/remediations/${id}/execute`,
    null,
    {
      ...auth(token),
      timeout: 60000,
    },
  )
  return response.data
}

export async function verifyRecovery(id, token) {
  const response = await api.post(
    `/remediations/${id}/verify`,
    null,
    auth(token),
  )
  return response.data
}
