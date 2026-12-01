import axios from "axios";
import { API_BASE_URL } from "@/lib/config";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const reqId = crypto.randomUUID();
  config.headers["X-Request-ID"] = reqId;
  return config;
});
