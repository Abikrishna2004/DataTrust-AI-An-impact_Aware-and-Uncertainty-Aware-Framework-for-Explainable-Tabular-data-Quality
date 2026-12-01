import React from "react";
import { useLocation } from "react-router-dom";
import {
  CheckSquare,
  ListFilter,
  Sparkles,
  Wrench,
  Cpu,
  ShieldCheck,
  BarChart3,
  GitBranch,
  FileText,
  Clock,
  ShieldAlert,
} from "lucide-react";

interface PlaceholderDetails {
  title: string;
  category: string;
  icon: React.ComponentType<{ className?: string }>;
  description: string;
  ruleCitation: string;
  algorithms: string[];
}

const MODULE_REGISTRY: Record<string, PlaceholderDetails> = {
  "/quality": {
    title: "Quality Assessment",
    category: "Module 2",
    icon: CheckSquare,
    description:
      "Automated profiling across completeness, uniqueness, conformity, consistency, and distribution stability dimensions.",
    ruleCitation: "Scientific Rule 1: Measures compliance with selected checks; never claims factual truth.",
    algorithms: ["Z-score & IQR outlier scans", "Regex conformity", "Cross-column conditional checks"],
  },
  "/prioritization": {
    title: "Impact-Aware Issue Prioritization",
    category: "Module 3",
    icon: ListFilter,
    description:
      "Ranks detected quality issues not by raw error count, but by projected downstream utility regression.",
    ruleCitation: "Scientific Rule 7: Strict evaluation splits; never tune thresholds on test partitions.",
    algorithms: ["Leave-one-out feature ablation", "Shapley value approximation", "Downstream task gradient impact"],
  },
  "/explanations": {
    title: "AI Explanations & Natural Language Summaries",
    category: "Module 4",
    icon: Sparkles,
    description:
      "Generates clear, contextual explanations of detected issues and recommended corrective actions.",
    ruleCitation: "Scientific Rule 3: The LLM explains and recommends only. It never edits data or invents values.",
    algorithms: ["Deterministic prompt templates", "Safety guardrail checks", "Audit verification tokens"],
  },
  "/repair": {
    title: "Interactive Repair Workspace",
    category: "Module 5",
    icon: Wrench,
    description:
      "Enables human-in-the-loop review, approval, and execution of validated, whitelisted repair functions.",
    ruleCitation: "Scientific Rule 2 & 4: Never auto-delete outliers. All repairs produce immutable child versions.",
    algorithms: ["Whitelisted Python repair functions", "Type-safe parameter validation", "Reversible rollback logs"],
  },
  "/simulator": {
    title: "Counterfactual Downstream Simulator",
    category: "Module 6",
    icon: Cpu,
    description:
      "Simulates downstream model metric impact (AUC, F1, RMSE) before committing data repairs.",
    ruleCitation: "Scientific Rule 5: Every reported metric is derived from logged runs, never fabricated.",
    algorithms: ["Surrogate regressor simulation", "Monte Carlo delta estimation", "Confidence interval bounds"],
  },
  "/trust-score": {
    title: "Trust Score Engine & Dimensional Radar",
    category: "Module 7",
    icon: ShieldCheck,
    description:
      "Calculates multi-dimensional Trust Scores with calibrated confidence intervals and breakdown radars.",
    ruleCitation: "Scientific Rule 1: Context-sensitive Trust Score measuring verification compliance.",
    algorithms: ["Multi-attribute utility theory", "ECE calibration weighting", "Brier score tracking"],
  },
  "/analytics": {
    title: "Downstream Impact Analytics",
    category: "Module 8",
    icon: BarChart3,
    description:
      "Deep comparative analytics evaluating model performance before and after applied repair workflows.",
    ruleCitation: "Scientific Rule 8: Negative results reported with equal fidelity and transparency.",
    algorithms: ["Paired Wilcoxon signed-rank tests", "Cliff's delta effect sizing", "Reliability curves"],
  },
  "/provenance": {
    title: "Provenance & Version Lineage Audit",
    category: "Module 9",
    icon: GitBranch,
    description:
      "Cryptographically verified parent-child version chain with SHA-256 digests and approval attribution.",
    ruleCitation: "Scientific Rule 4: Original data is immutable; every change creates an auditable version.",
    algorithms: ["SHA-256 merkle DAG", "Actor attribution log", "Reversible delta patches"],
  },
  "/reports": {
    title: "Audit Reports & Certification Export",
    category: "Module 10",
    icon: FileText,
    description:
      "Exports regulatory compliance reports, reproducible experiment manifests, and dataset quality certifications.",
    ruleCitation: "Scientific Rule 12: Fixed seeds, YAML configuration hashes, and git commit pinning.",
    algorithms: ["PDF certification generation", "Machine-readable JSON schema export", "Reproducibility metadata"],
  },
};

export function ModulePlaceholderPage(): React.ReactElement {
  const location = useLocation();
  const moduleInfo =
    MODULE_REGISTRY[location.pathname] || {
      title: "Scientific Module",
      category: "Planned Pipeline",
      icon: Clock,
      description: "This analytics module is scheduled in accordance with the project implementation plan.",
      ruleCitation: "AGENTS.md Scientific Guidelines",
      algorithms: ["Deterministic Execution", "Audit Logging"],
    };

  const Icon = moduleInfo.icon;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Banner */}
      <div className="rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-2xl bg-primary/10 text-primary flex items-center justify-center flex-shrink-0">
            <Icon className="w-6 h-6" />
          </div>
          <div className="flex-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-primary">
              {moduleInfo.category}
            </span>
            <h1 className="text-2xl font-bold tracking-tight text-foreground mt-0.5">
              {moduleInfo.title}
            </h1>
            <p className="text-sm text-muted-foreground mt-2 max-w-2xl leading-relaxed">
              {moduleInfo.description}
            </p>
          </div>
        </div>

        {/* Scientific Rule Alert */}
        <div className="mt-6 p-4 rounded-xl border border-primary/20 bg-primary/5 flex items-start gap-3">
          <ShieldAlert className="w-5 h-5 text-primary flex-shrink-0 mt-0.5" />
          <div className="text-xs">
            <p className="font-semibold text-foreground">Governing Scientific Rule</p>
            <p className="text-muted-foreground mt-0.5">{moduleInfo.ruleCitation}</p>
          </div>
        </div>

        {/* Algorithm Registry Preview */}
        <div className="mt-6 pt-6 border-t border-border">
          <h2 className="text-xs font-bold uppercase tracking-wider text-foreground mb-3">
            Registered Algorithms & Pipelines
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {moduleInfo.algorithms.map((algo) => (
              <div
                key={algo}
                className="p-3 rounded-lg border border-border bg-muted/40 text-xs text-foreground font-medium flex items-center gap-2"
              >
                <div className="w-1.5 h-1.5 rounded-full bg-primary" />
                <span>{algo}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
