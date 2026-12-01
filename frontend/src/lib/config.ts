export const LOCAL_API_URL = "/api/v1";
export const LOCAL_DIRECT_API_URL = "http://localhost:8000/api/v1";
export const RENDER_API_URL =
  "https://datatrust-ai-an-impact-aware-and.onrender.com/api/v1";

/**
 * Resolve backend API base URL:
 * 1. Explicit VITE_API_URL environment variable (if provided)
 * 2. Localhost Vite proxy (/api/v1 -> http://localhost:8000) when running locally
 * 3. Render production backend URL otherwise
 */
export function getApiBaseUrl(): string {
  const envUrl = import.meta.env.VITE_API_URL;
  if (envUrl && typeof envUrl === "string" && envUrl.trim().length > 0) {
    return envUrl.trim().replace(/\/+$/, "");
  }

  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host === "localhost" || host === "127.0.0.1") {
      return LOCAL_API_URL;
    }
  }

  return RENDER_API_URL;
}

export const API_BASE_URL = getApiBaseUrl();
