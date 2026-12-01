export interface HealthStatus {
  status: string;
  version: string;
  timestamp: string;
  environment: string;
}

export interface MetricSummary {
  name: string;
  value: string | number;
  change?: string;
  description: string;
}
