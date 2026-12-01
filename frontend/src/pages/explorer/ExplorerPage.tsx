import React, { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Table as TableIcon,
  Search,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ShieldAlert,
  Hash,
  Binary,
  Layers,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { api } from "@/lib/api";
import { Dataset, DatasetPreview } from "@/types/dataset";
import { EmptyState } from "@/components/common/EmptyState";

type SortDirection = "asc" | "desc" | null;

export function ExplorerPage(): React.ReactElement {
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedDatasetId = searchParams.get("datasetId") || "";

  const [searchQuery, setSearchQuery] = useState<string>("");
  const [sortColIndex, setSortColIndex] = useState<number | null>(null);
  const [sortDirection, setSortDirection] = useState<SortDirection>(null);
  const [page, setPage] = useState<number>(1);
  const pageSize = 10;

  // 1. Fetch user's datasets
  const { data: datasets = [] } = useQuery<Dataset[]>({
    queryKey: ["datasets"],
    queryFn: async () => {
      const res = await api.get<Dataset[]>("/datasets");
      return res.data;
    },
  });

  const activeDatasetId = selectedDatasetId || (datasets.length > 0 ? datasets[0].id : "");

  // 2. Fetch preview for active dataset
  const {
    data: preview,
    isLoading: isPreviewLoading,
    error: previewError,
  } = useQuery<DatasetPreview>({
    queryKey: ["dataset-preview", activeDatasetId],
    queryFn: async () => {
      if (!activeDatasetId) throw new Error("No dataset selected");
      const res = await api.get<DatasetPreview>(`/datasets/${activeDatasetId}/preview`);
      return res.data;
    },
    enabled: !!activeDatasetId,
  });

  const handleDatasetChange = (newId: string) => {
    setSearchParams({ datasetId: newId });
    setPage(1);
    setSortColIndex(null);
    setSortDirection(null);
  };

  const handleSort = (index: number) => {
    if (sortColIndex === index) {
      if (sortDirection === "asc") setSortDirection("desc");
      else if (sortDirection === "desc") {
        setSortDirection(null);
        setSortColIndex(null);
      }
    } else {
      setSortColIndex(index);
      setSortDirection("asc");
    }
  };

  // Filter and sort preview rows
  let displayedRows = preview?.rows ? [...preview.rows] : [];

  if (searchQuery.trim()) {
    const q = searchQuery.toLowerCase();
    displayedRows = displayedRows.filter((row) =>
      row.some((cell) => String(cell).toLowerCase().includes(q))
    );
  }

  if (sortColIndex !== null && sortDirection !== null) {
    displayedRows.sort((a, b) => {
      const valA = a[sortColIndex];
      const valB = b[sortColIndex];
      if (valA === valB) return 0;
      if (valA === null || valA === undefined) return 1;
      if (valB === null || valB === undefined) return -1;

      const comp = String(valA).localeCompare(String(valB), undefined, { numeric: true });
      return sortDirection === "asc" ? comp : -comp;
    });
  }

  // Pagination
  const totalPages = Math.ceil(displayedRows.length / pageSize) || 1;
  const paginatedRows = displayedRows.slice((page - 1) * pageSize, page * pageSize);

  // Helper for column badge color
  const getColTypeBadge = (header: string) => {
    const lower = header.toLowerCase();
    if (lower.includes("id") || lower.includes("key")) {
      return { label: "identifier", color: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20" };
    }
    if (lower.includes("date") || lower.includes("time") || lower.includes("year")) {
      return { label: "datetime", color: "bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20" };
    }
    if (lower.includes("price") || lower.includes("amount") || lower.includes("score") || lower.includes("count") || lower.includes("age")) {
      return { label: "numeric", color: "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20" };
    }
    return { label: "string", color: "bg-muted text-muted-foreground border-border" };
  };

  if (datasets.length === 0) {
    return (
      <EmptyState
        icon={TableIcon}
        title="No Datasets to Explore"
        description="Ingest a dataset first using the Upload tab to view tabular schemas and preview records."
      />
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Selector & Stats */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Dataset Explorer</h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Paginated schema inspection, formula sanitization, and column type badges
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs font-semibold text-muted-foreground whitespace-nowrap">
            Selected Dataset:
          </label>
          <select
            value={activeDatasetId}
            onChange={(e) => handleDatasetChange(e.target.value)}
            className="px-3.5 py-2 rounded-xl border border-input bg-card text-xs font-semibold text-foreground focus:outline-none focus:ring-2 focus:ring-primary/40 shadow-sm"
          >
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.domain || "General"})
              </option>
            ))}
          </select>
        </div>
      </div>

      {preview && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="p-3.5 rounded-xl border border-border bg-card flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-primary/10 text-primary flex items-center justify-center">
              <Layers className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[10px] uppercase font-semibold text-muted-foreground">Version</p>
              <p className="text-sm font-bold text-foreground">v{preview.version_number}</p>
            </div>
          </div>

          <div className="p-3.5 rounded-xl border border-border bg-card flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-blue-500/10 text-blue-500 flex items-center justify-center">
              <Hash className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[10px] uppercase font-semibold text-muted-foreground">Records</p>
              <p className="text-sm font-bold text-foreground">{preview.total_rows.toLocaleString()}</p>
            </div>
          </div>

          <div className="p-3.5 rounded-xl border border-border bg-card flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/10 text-emerald-500 flex items-center justify-center">
              <Binary className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[10px] uppercase font-semibold text-muted-foreground">Encoding</p>
              <p className="text-sm font-bold text-foreground uppercase">{preview.detected_encoding}</p>
            </div>
          </div>

          <div className="p-3.5 rounded-xl border border-border bg-card flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-purple-500/10 text-purple-500 flex items-center justify-center">
              <TableIcon className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[10px] uppercase font-semibold text-muted-foreground">Delimiter</p>
              <p className="text-sm font-bold text-foreground font-mono">
                {preview.detected_delimiter === "\t" ? "TAB" : `"${preview.detected_delimiter}"`}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Formula Injection Security Alert */}
      {preview?.formula_injections_detected && preview.formula_injections_detected.length > 0 && (
        <div className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300 flex items-start gap-3">
          <ShieldAlert className="w-5 h-5 flex-shrink-0 mt-0.5 text-amber-500" />
          <div className="text-xs">
            <p className="font-semibold">Formula Injection Indicators Detected (CWE-1236)</p>
            <p className="mt-0.5 opacity-90">
              {preview.formula_injections_detected.length} cells begin with formula prefix characters
              (=, +, -, @). Values have been escaped with single quotes to prevent spreadsheet execution.
            </p>
          </div>
        </div>
      )}

      {/* Table & Controls */}
      <div className="rounded-2xl border border-border bg-card shadow-sm overflow-hidden">
        {/* Table Toolbar */}
        <div className="p-4 border-b border-border flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="relative max-w-sm w-full">
            <Search className="w-4 h-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Filter preview rows..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setPage(1);
              }}
              className="w-full pl-9 pr-3.5 py-2 rounded-xl border border-input bg-background text-xs text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/40"
            />
          </div>

          <div className="text-xs text-muted-foreground">
            Showing <span className="font-semibold text-foreground">{paginatedRows.length}</span> of{" "}
            <span className="font-semibold text-foreground">{displayedRows.length}</span> preview rows
          </div>
        </div>

        {/* Tabular Preview */}
        {isPreviewLoading ? (
          <div className="p-16 text-center">
            <div className="w-8 h-8 border-3 border-primary border-t-transparent rounded-full animate-spin mx-auto mb-3" />
            <p className="text-xs text-muted-foreground font-medium">Loading preview records...</p>
          </div>
        ) : previewError ? (
          <div className="p-8 text-center text-xs text-destructive">
            Could not load preview. Please confirm dataset permissions.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-muted/60 border-b border-border font-semibold text-foreground">
                <tr>
                  <th className="px-4 py-3 text-muted-foreground w-12 text-center">#</th>
                  {preview?.headers.map((header, idx) => {
                    const badge = getColTypeBadge(header);
                    return (
                      <th
                        key={header}
                        onClick={() => handleSort(idx)}
                        className="px-4 py-3 cursor-pointer hover:bg-muted/80 transition-colors select-none"
                      >
                        <div className="flex items-center gap-2">
                          <span className="font-semibold">{header}</span>
                          <span className={`text-[9px] px-1.5 py-0.2 rounded border font-mono ${badge.color}`}>
                            {badge.label}
                          </span>
                          <span className="text-muted-foreground">
                            {sortColIndex === idx ? (
                              sortDirection === "asc" ? (
                                <ArrowUp className="w-3 h-3 text-primary" />
                              ) : (
                                <ArrowDown className="w-3 h-3 text-primary" />
                              )
                            ) : (
                              <ArrowUpDown className="w-3 h-3 opacity-30" />
                            )}
                          </span>
                        </div>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {paginatedRows.length === 0 ? (
                  <tr>
                    <td
                      colSpan={(preview?.headers.length || 0) + 1}
                      className="px-4 py-8 text-center text-muted-foreground"
                    >
                      No records match filter criteria.
                    </td>
                  </tr>
                ) : (
                  paginatedRows.map((row, rIdx) => (
                    <tr key={rIdx} className="hover:bg-muted/30 transition-colors font-mono">
                      <td className="px-4 py-2.5 text-center text-muted-foreground/60 select-none">
                        {(page - 1) * pageSize + rIdx + 1}
                      </td>
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="px-4 py-2.5 truncate max-w-xs text-foreground">
                          {cell !== null && cell !== undefined ? String(cell) : (
                            <span className="text-muted-foreground/40 italic">null</span>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Controls */}
        <div className="p-4 border-t border-border flex items-center justify-between">
          <p className="text-xs text-muted-foreground">
            Page <span className="font-semibold text-foreground">{page}</span> of{" "}
            <span className="font-semibold text-foreground">{totalPages}</span>
          </p>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="p-1.5 rounded-lg border border-border text-foreground hover:bg-muted disabled:opacity-40 transition-colors"
              aria-label="Previous page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
              className="p-1.5 rounded-lg border border-border text-foreground hover:bg-muted disabled:opacity-40 transition-colors"
              aria-label="Next page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
