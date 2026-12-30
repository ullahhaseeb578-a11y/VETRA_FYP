import axios from 'axios';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://127.0.0.1:8000';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

export function extractApiError(error, fallbackMessage = 'Something went wrong. Please try again.') {
  const data = error?.response?.data;
  if (data?.detail) {
    if (typeof data.detail === 'string') {
      return {
        message: data.detail,
        errorCode: data.error_code || null,
        stage: data.stage || null,
      };
    }
    if (Array.isArray(data.detail) && data.detail[0]?.msg) {
      return {
        message: data.detail[0].msg,
        errorCode: 'validation_error',
        stage: 'request',
      };
    }
  }

  if (error?.code === 'ECONNABORTED') {
    return {
      message: 'The request timed out. Please verify the backend server is running and try again.',
      errorCode: 'timeout',
      stage: 'network',
    };
  }

  if (error?.request && !error?.response) {
    return {
      message: `Unable to reach the VETRA backend at ${API_BASE_URL}. Please ensure the server is running.`,
      errorCode: 'network_error',
      stage: 'network',
    };
  }

  return {
    message: fallbackMessage,
    errorCode: null,
    stage: null,
  };
}

export async function checkBackendHealth() {
  const response = await apiClient.get('/api/health');
  return response.data;
}

export async function getDashboardStats(limit = 5) {
  const response = await apiClient.get('/api/documents/stats', {
    params: { limit },
  });
  return response.data;
}

export async function getDocuments(filters = {}, signal) {
  const params = {};
  if (filters.q) params.q = filters.q;
  if (filters.file_type) params.file_type = filters.file_type;
  if (filters.extraction_status) params.extraction_status = filters.extraction_status;

  const response = await apiClient.get('/api/documents', { params, signal });
  return response.data;
}

export async function getDocumentById(documentId) {
  const response = await apiClient.get(`/api/documents/${documentId}`);
  return response.data;
}

export async function getDocumentText(documentId) {
  const response = await apiClient.get(`/api/documents/${documentId}/text`);
  return response.data;
}

export async function uploadDocument(file, onUploadProgress) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post('/api/documents/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    timeout: 180000,
    onUploadProgress,
  });
  return response.data;
}

export async function deleteDocument(documentId) {
  const response = await apiClient.delete(`/api/documents/${documentId}`);
  return response.data;
}

export async function processDocument(documentId) {
  const response = await apiClient.post(`/api/documents/${documentId}/process`, null, {
    timeout: 120000,
  });
  return response.data;
}

export async function getDocumentRequirements(documentId, filters = {}, signal) {
  const params = {};
  if (filters.q) params.q = filters.q;

  const response = await apiClient.get(`/api/documents/${documentId}/requirements`, {
    params,
    signal,
  });
  return response.data;
}

export async function getAllRequirements(filters = {}, signal) {
  const params = {};
  if (filters.document_id) params.document_id = filters.document_id;
  if (filters.q) params.q = filters.q;

  const response = await apiClient.get('/api/requirements', { params, signal });
  return response.data;
}

export async function getRequirementById(requirementId) {
  const response = await apiClient.get(`/api/requirements/${requirementId}`);
  return response.data;
}

export default apiClient;
