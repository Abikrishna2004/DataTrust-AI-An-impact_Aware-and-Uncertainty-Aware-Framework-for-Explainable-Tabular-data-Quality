import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "@/context/ThemeContext";
import { ToastProvider } from "@/context/ToastContext";
import { AuthProvider } from "@/context/AuthContext";
import { ErrorBoundary } from "@/components/common/ErrorBoundary";
import { ProtectedRoute } from "@/components/common/ProtectedRoute";
import { AppLayout } from "@/components/layout/AppLayout";
import { LoginPage } from "@/pages/auth/LoginPage";
import { RegisterPage } from "@/pages/auth/RegisterPage";
import { DashboardPage } from "@/pages/dashboard/DashboardPage";
import { UploadPage } from "@/pages/upload/UploadPage";
import { ExplorerPage } from "@/pages/explorer/ExplorerPage";
import { ModulePlaceholderPage } from "@/pages/placeholder/ModulePlaceholderPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App(): React.ReactElement {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <ToastProvider>
          <QueryClientProvider client={queryClient}>
            <AuthProvider>
              <BrowserRouter>
                <Routes>
                  {/* Public Authentication Routes */}
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/register" element={<RegisterPage />} />

                  {/* Protected Application Workspace */}
                  <Route
                    path="/"
                    element={
                      <ProtectedRoute>
                        <AppLayout />
                      </ProtectedRoute>
                    }
                  >
                    <Route index element={<Navigate to="/dashboard" replace />} />
                    <Route path="dashboard" element={<DashboardPage />} />
                    <Route path="upload" element={<UploadPage />} />
                    <Route path="explorer" element={<ExplorerPage />} />

                    {/* Scientific Analysis & Governance Placeholders */}
                    <Route path="quality" element={<ModulePlaceholderPage />} />
                    <Route path="prioritization" element={<ModulePlaceholderPage />} />
                    <Route path="explanations" element={<ModulePlaceholderPage />} />
                    <Route path="repair" element={<ModulePlaceholderPage />} />
                    <Route path="simulator" element={<ModulePlaceholderPage />} />
                    <Route path="trust-score" element={<ModulePlaceholderPage />} />
                    <Route path="analytics" element={<ModulePlaceholderPage />} />
                    <Route path="provenance" element={<ModulePlaceholderPage />} />
                    <Route path="reports" element={<ModulePlaceholderPage />} />
                  </Route>

                  {/* Catch-all */}
                  <Route path="*" element={<Navigate to="/dashboard" replace />} />
                </Routes>
              </BrowserRouter>
            </AuthProvider>
          </QueryClientProvider>
        </ToastProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}
export default App;
