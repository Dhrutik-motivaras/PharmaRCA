import axios from 'axios';

// One place to change the backend address.
export const API_BASE_URL = 'http://localhost:8000';

const client = axios.create({
  baseURL: API_BASE_URL,
  // The AI workflow can take 10-30 seconds, so allow a generous timeout.
  timeout: 120000,
});

// Turn any axios/FastAPI error into one readable sentence.
export function getApiErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (Array.isArray(detail)) {
    return detail.map((item) => item?.msg || String(item)).join(' ');
  }
  if (typeof detail === 'string' && detail) {
    return detail;
  }

  // No response at all means the request never reached the backend.
  if (!error?.response) {
    if (error?.code === 'ECONNABORTED') {
      return 'The server took too long to respond. Please try again.';
    }
    return `Cannot reach the server. Make sure the backend is running at ${API_BASE_URL}.`;
  }

  return `The server returned an error (${error.response.status}). Please try again.`;
}

// POST /api/extract-text (multipart, field name "file")
export async function extractPdfText(file) {
  const body = new FormData();
  body.append('file', file);

  // Do not set Content-Type manually: the browser adds the multipart boundary.
  const response = await client.post('/api/extract-text', body);
  return response.data;
}

// POST /api/analyze
export async function analyzeText(text) {
  const response = await client.post('/api/analyze', { text });
  return response.data;
}

// POST /api/investigations
export async function createInvestigation(payload) {
  const response = await client.post('/api/investigations', payload);
  return response.data;
}

// PUT /api/investigations/{id}
export async function updateInvestigation(id, payload) {
  const response = await client.put(`/api/investigations/${id}`, payload);
  return response.data;
}

// GET /api/investigations
export async function fetchInvestigations() {
  const response = await client.get('/api/investigations');
  return response.data;
}

// GET /api/investigations/{id}
export async function fetchInvestigation(id) {
  const response = await client.get(`/api/investigations/${id}`);
  return response.data;
}
