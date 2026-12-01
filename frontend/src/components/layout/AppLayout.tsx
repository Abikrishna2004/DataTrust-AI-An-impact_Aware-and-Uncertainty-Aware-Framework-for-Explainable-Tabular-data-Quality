import React, { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

const ROUTE_TITLES: Record<string, string> = {
  "/dashboard": "System Dashboard",
  "/upload": "Upload & Ingest Dataset",
  "/explorer": "Dataset Explorer",
  "/quality": "Quality Assessment",
  "/prioritization": "Impact-Aware Issue Prioritization",
  "/explanations": "AI Explanations & Natural Language Summaries",
  "/repair": "Interactive Repair Workspace",
  "/simulator": "Counterfactual Downstream Simulator",
  "/trust-score": "Trust Score & Dimensional Radar",
  "/analytics": "Downstream Impact Analytics",
  "/provenance": "Provenance & Version Audit Trail",
  "/reports": "Audit Reports & Certification Export",
};

export function AppLayout(): React.ReactElement {
  const [collapsed, setCollapsed] = useState<boolean>(false);
  const location = useLocation();

  const currentTitle = ROUTE_TITLES[location.pathname] || "Data Trust Platform";

  return (
    <div className="min-h-screen flex bg-background text-foreground">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
      <div className="flex-1 flex flex-col min-w-0">
        <TopBar pageTitle={currentTitle} />
        <main className="flex-1 p-6 md:p-8 overflow-y-auto">
          <div className="max-w-7xl mx-auto">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
