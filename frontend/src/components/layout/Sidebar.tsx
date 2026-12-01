import React from "react";
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  UploadCloud,
  Table,
  CheckSquare,
  ListFilter,
  Sparkles,
  Wrench,
  Cpu,
  ShieldCheck,
  BarChart3,
  GitBranch,
  FileText,
  Shield,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

interface NavItem {
  name: string;
  path: string;
  icon: React.ComponentType<{ className?: string }>;
  isLive: boolean;
  category?: string;
}

const NAV_ITEMS: NavItem[] = [
  { name: "Dashboard", path: "/dashboard", icon: LayoutDashboard, isLive: true, category: "Data Management" },
  { name: "Dataset Upload", path: "/upload", icon: UploadCloud, isLive: true, category: "Data Management" },
  { name: "Dataset Explorer", path: "/explorer", icon: Table, isLive: true, category: "Data Management" },
  { name: "Quality Assessment", path: "/quality", icon: CheckSquare, isLive: false, category: "Evaluation & Trust" },
  { name: "Issue Prioritization", path: "/prioritization", icon: ListFilter, isLive: false, category: "Evaluation & Trust" },
  { name: "AI Explanations", path: "/explanations", icon: Sparkles, isLive: false, category: "Evaluation & Trust" },
  { name: "Repair Workspace", path: "/repair", icon: Wrench, isLive: false, category: "Repairs & Counterfactuals" },
  { name: "Counterfactual Simulator", path: "/simulator", icon: Cpu, isLive: false, category: "Repairs & Counterfactuals" },
  { name: "Trust Score", path: "/trust-score", icon: ShieldCheck, isLive: false, category: "Analytics & Governance" },
  { name: "Impact Analytics", path: "/analytics", icon: BarChart3, isLive: false, category: "Analytics & Governance" },
  { name: "Provenance & Audit", path: "/provenance", icon: GitBranch, isLive: false, category: "Analytics & Governance" },
  { name: "Reports", path: "/reports", icon: FileText, isLive: false, category: "Analytics & Governance" },
];

export function Sidebar({ collapsed, onToggle }: SidebarProps): React.ReactElement {
  return (
    <aside
      className={`relative flex flex-col bg-card border-r border-border transition-all duration-300 z-30 ${
        collapsed ? "w-18" : "w-64"
      }`}
    >
      {/* Brand Header */}
      <div className="h-16 flex items-center px-4 border-b border-border justify-between">
        <div className="flex items-center gap-3 overflow-hidden">
          <div className="w-9 h-9 rounded-xl bg-primary/10 text-primary flex items-center justify-center flex-shrink-0 shadow-sm">
            <Shield className="w-5 h-5 text-primary" />
          </div>
          {!collapsed && (
            <div className="flex flex-col">
              <span className="font-bold text-sm tracking-tight text-foreground flex items-center gap-1.5">
                Data Trust
                <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-primary/10 text-primary">
                  Platform
                </span>
              </span>
              <span className="text-[11px] text-muted-foreground font-medium">Compliance & Repairs</span>
            </div>
          )}
        </div>
        <button
          onClick={onToggle}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="p-1.5 rounded-lg text-muted-foreground hover:bg-muted hover:text-foreground transition-colors"
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Navigation List */}
      <div className="flex-1 overflow-y-auto py-4 px-2.5 space-y-1">
        {NAV_ITEMS.map((item, index) => {
          const Icon = item.icon;
          const showCategory =
            !collapsed &&
            item.category &&
            (index === 0 || NAV_ITEMS[index - 1].category !== item.category);

          return (
            <React.Fragment key={item.path}>
              {showCategory && (
                <div className="pt-3 pb-1 px-3 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/70">
                  {item.category}
                </div>
              )}
              <NavLink
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition-colors group relative ${
                    isActive
                      ? "bg-primary text-primary-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground hover:bg-muted/80"
                  }`
                }
                title={collapsed ? item.name : undefined}
              >
                <Icon className="w-4 h-4 flex-shrink-0" />
                {!collapsed && (
                  <div className="flex items-center justify-between flex-1 truncate">
                    <span className="truncate">{item.name}</span>
                    {!item.isLive && (
                      <span className="text-[9px] px-1.5 py-0.2 rounded-full border border-border/80 text-muted-foreground bg-background/50">
                        Planned
                      </span>
                    )}
                  </div>
                )}
              </NavLink>
            </React.Fragment>
          );
        })}
      </div>

      {/* Scientific Principle Reminder */}
      {!collapsed && (
        <div className="p-3 m-3 rounded-xl bg-muted/40 border border-border/60 text-[11px] text-muted-foreground">
          <p className="font-semibold text-foreground flex items-center gap-1 mb-1">
            <ShieldCheck className="w-3.5 h-3.5 text-primary" /> Rule 1 Guarantee
          </p>
          <p className="leading-snug text-[10.5px]">
            Trust Score measures compliance with quality checks. Never claims factual truth.
          </p>
        </div>
      )}
    </aside>
  );
}
