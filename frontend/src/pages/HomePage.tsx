import React from "react";
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck, Activity, Database, CheckCircle2, AlertCircle } from "lucide-react";
import { apiClient } from "@/api/client";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import type { HealthStatus } from "@/types";

export function HomePage(): React.ReactElement {
  const { data: health, isLoading, isError, refetch } = useQuery<HealthStatus>({
    queryKey: ["health"],
    queryFn: async () => {
      const res = await apiClient.get<HealthStatus>("/health");
      return res.data;
    },
    refetchInterval: 30000,
  });

  return (
    <div className="min-h-screen bg-slate-50 p-8">
      <div className="mx-auto max-w-5xl space-y-8">
        <header className="flex items-center justify-between border-b border-slate-200 pb-6">
          <div className="flex items-center space-x-3">
            <ShieldCheck className="h-9 w-9 text-blue-600" />
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-slate-900">Data Trust Platform</h1>
              <p className="text-sm text-slate-500">Context-Sensitive Quality Assessment & Uncertainty-Aware Repair</p>
            </div>
          </div>
          <div className="flex items-center space-x-2">
            <Button variant="outline" size="sm" onClick={() => void refetch()}>
              Refresh Status
            </Button>
          </div>
        </header>

        <section className="grid gap-6 md:grid-cols-3">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">System Status</CardTitle>
              <Activity className="h-4 w-4 text-slate-500" />
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <div className="text-sm text-slate-400">Checking health...</div>
              ) : isError ? (
                <div className="flex items-center space-x-2 text-sm font-semibold text-red-600">
                  <AlertCircle className="h-4 w-4" />
                  <span>Backend Offline</span>
                </div>
              ) : (
                <div className="flex items-center space-x-2 text-sm font-semibold text-emerald-600">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>{health?.status.toUpperCase()}</span>
                </div>
              )}
              <p className="mt-1 text-xs text-slate-500">
                {health ? `v${health.version} (${health.environment})` : "Connecting to API..."}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">Compliance Semantics</CardTitle>
              <ShieldCheck className="h-4 w-4 text-slate-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">Scientific Rule 1</div>
              <p className="mt-1 text-xs text-slate-500">Measures check compliance, never unverified real-world truth.</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">Storage & Provenance</CardTitle>
              <Database className="h-4 w-4 text-slate-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">Immutable</div>
              <p className="mt-1 text-xs text-slate-500">Repairs produce versioned, fully reversible datasets.</p>
            </CardContent>
          </Card>
        </section>
      </div>
    </div>
  );
}
