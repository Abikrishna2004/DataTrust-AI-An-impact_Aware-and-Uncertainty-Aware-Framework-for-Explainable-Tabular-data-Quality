import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  UploadCloud,
  Database,
  Layers,
  ShieldCheck,
  ArrowUpRight,
  Clock,
  Sparkles,
  ExternalLink,
} from "lucide-react";
import { api } from "@/lib/api";
import { Dataset } from "@/types/dataset";
import { EmptyState } from "@/components/common/EmptyState";

export function DashboardPage(): React.ReactElement {
  const navigate = useNavigate();

  const { data: datasets = [], isLoading, error } = useQuery<Dataset[]>({
    queryKey: ["datasets"],
    queryFn: async () => {
      const res = await api.get<Dataset[]>("/datasets");
      return res.data;
    },
  });

  const totalDatasets = datasets.length;
  // Calculate total rows if datasets have versions loaded
  const totalRows = datasets.reduce((sum, d) => {
    const latestVersion = d.versions?.[0];
    return sum + (latestVersion?.row_count || 0);
  }, 0);

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <div className="relative overflow-hidden rounded-2xl border border-primary/20 bg-gradient-to-r from-primary/10 via-primary/5 to-transparent p-6 md:p-8">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 relative z-10">
          <div>
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-primary/20 text-primary mb-3">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Scientific Data Governance</span>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold tracking-tight text-foreground">
              Data Trust Analytics
            </h1>
            <p className="text-sm text-muted-foreground mt-1 max-w-xl">
              Impact-aware data cleansing, calibrated Trust Scores, and reversible repair workflows
              governed by strict scientific rules.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-primary-foreground text-sm font-semibold shadow-md hover:opacity-95 transition-all"
            >
              <UploadCloud className="w-4 h-4" />
              Upload Dataset
            </Link>
          </div>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-5 rounded-xl border border-border bg-card shadow-sm flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Total Datasets
            </p>
            <h3 className="text-2xl font-bold text-foreground mt-1">{totalDatasets}</h3>
          </div>
          <div className="w-10 h-10 rounded-xl bg-primary/10 text-primary flex items-center justify-center">
            <Database className="w-5 h-5" />
          </div>
        </div>

        <div className="p-5 rounded-xl border border-border bg-card shadow-sm flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Cataloged Records
            </p>
            <h3 className="text-2xl font-bold text-foreground mt-1">
              {totalRows > 0 ? totalRows.toLocaleString() : "Active"}
            </h3>
          </div>
          <div className="w-10 h-10 rounded-xl bg-blue-500/10 text-blue-500 flex items-center justify-center">
            <Layers className="w-5 h-5" />
          </div>
        </div>

        <div className="p-5 rounded-xl border border-border bg-card shadow-sm flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Trust Engine Status
            </p>
            <h3 className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1 flex items-center gap-1.5">
              Calibrated
            </h3>
          </div>
          <div className="w-10 h-10 rounded-xl bg-emerald-500/10 text-emerald-500 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5" />
          </div>
        </div>

        <div className="p-5 rounded-xl border border-border bg-card shadow-sm flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Audit Compliance
            </p>
            <h3 className="text-2xl font-bold text-foreground mt-1">100% Immutable</h3>
          </div>
          <div className="w-10 h-10 rounded-xl bg-purple-500/10 text-purple-500 flex items-center justify-center">
            <Clock className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* Datasets Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-foreground tracking-tight">Active Datasets</h2>
            <p className="text-xs text-muted-foreground">
              Cataloged datasets available for quality profiling and downstream counterfactuals
            </p>
          </div>
          {datasets.length > 0 && (
            <Link
              to="/upload"
              className="text-xs font-semibold text-primary hover:underline flex items-center gap-1"
            >
              + Ingest New Version
            </Link>
          )}
        </div>

        {isLoading ? (
          <div className="p-12 text-center rounded-xl border border-border bg-card">
            <div className="w-7 h-7 border-3 border-primary border-t-transparent rounded-full animate-spin mx-auto mb-2" />
            <p className="text-xs text-muted-foreground">Loading datasets...</p>
          </div>
        ) : error ? (
          <div className="p-6 rounded-xl border border-destructive/20 bg-destructive/10 text-destructive text-sm">
            Could not fetch datasets. Please ensure backend services are active.
          </div>
        ) : datasets.length === 0 ? (
          <EmptyState
            icon={Database}
            title="No Datasets Ingested"
            description="Upload your first tabular dataset (CSV, XLSX) to analyze quality dimensions, preview records, and compute Trust Scores."
            actionLabel="Upload Dataset"
            onAction={() => navigate("/upload")}
          />
        ) : (
          <div className="overflow-hidden rounded-xl border border-border bg-card shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-muted/50 border-b border-border text-xs uppercase font-semibold text-muted-foreground tracking-wider">
                  <tr>
                    <th className="px-6 py-3.5">Dataset Name</th>
                    <th className="px-6 py-3.5">Domain</th>
                    <th className="px-6 py-3.5">Format</th>
                    <th className="px-6 py-3.5">Ingested</th>
                    <th className="px-6 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {datasets.map((dataset) => (
                    <tr
                      key={dataset.id}
                      className="hover:bg-muted/30 transition-colors group"
                    >
                      <td className="px-6 py-4 font-semibold text-foreground">
                        <Link
                          to={`/explorer?datasetId=${dataset.id}`}
                          className="hover:text-primary transition-colors flex items-center gap-2"
                        >
                          {dataset.name}
                          <ArrowUpRight className="w-3.5 h-3.5 opacity-0 group-hover:opacity-100 transition-opacity text-primary" />
                        </Link>
                        {dataset.description && (
                          <p className="text-xs text-muted-foreground font-normal truncate max-w-xs mt-0.5">
                            {dataset.description}
                          </p>
                        )}
                      </td>
                      <td className="px-6 py-4">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium bg-muted text-foreground capitalize">
                          {dataset.domain || "General"}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-xs font-mono uppercase text-muted-foreground">
                        {dataset.format}
                      </td>
                      <td className="px-6 py-4 text-xs text-muted-foreground">
                        {new Date(dataset.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <Link
                          to={`/explorer?datasetId=${dataset.id}`}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-border bg-background hover:bg-muted text-xs font-medium text-foreground transition-colors"
                        >
                          <span>Explore</span>
                          <ExternalLink className="w-3 h-3 text-muted-foreground" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
