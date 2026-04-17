import type {
  AnalysisResult,
  RoiConfig,
  SessionCreateResponse,
  SessionStateResponse,
} from './types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000';

async function request<T>(input: RequestInfo, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init);
  if (!response.ok) {
    throw new Error(`API ${response.status}: ${await response.text()}`);
  }
  return response.json() as Promise<T>;
}

export async function createSession(): Promise<SessionCreateResponse> {
  return request<SessionCreateResponse>(`${API_BASE_URL}/api/session`, { method: 'POST' });
}

export async function saveRoi(sessionId: string, roiConfig: RoiConfig) {
  return request(`${API_BASE_URL}/api/session/${sessionId}/roi`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(roiConfig),
  });
}

export async function getSessionState(sessionId: string): Promise<SessionStateResponse> {
  return request<SessionStateResponse>(`${API_BASE_URL}/api/session/${sessionId}/state`);
}

export async function analyzeFrame(sessionId: string, blob: Blob): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append('session_id', sessionId);
  formData.append('image', blob, 'frame.jpg');
  return request<AnalysisResult>(`${API_BASE_URL}/api/analyze-frame`, {
    method: 'POST',
    body: formData,
  });
}

export function makeApiUrl(path: string | undefined | null) {
  if (!path) return null;
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  return `${API_BASE_URL}${path}`;
}
