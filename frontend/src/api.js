// frontend/src/api.js
// Axios instance pointing at the FastAPI backend.
// Reads VITE_API_URL from .env.local; falls back to http://localhost:8000.
import axios from "axios";

const baseURL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
});

// Attach token if present (set by auth service)
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("ccrts_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Normalize 422 errors into something easier for forms to read
api.interceptors.response.use(
  (resp) => resp,
  (error) => {
    const data = error.response?.data;
    if (data && Array.isArray(data.errors)) {
      // attach a friendly summary onto the error
      error.fieldErrors = Object.fromEntries(
        data.errors.map((e) => [e.field, e.message])
      );
      error.detail = data.detail || "Request failed";
    } else {
      error.detail = data?.detail || error.message || "Request failed";
    }
    return Promise.reject(error);
  }
);
