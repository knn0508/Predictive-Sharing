// API Types

export interface User {
  id: number;
  username: string;
  is_admin: boolean;
  created_at: string;
}

export interface Token {
  access_token: string;
  token_type: string;
}

export interface Dataset {
  id: number;
  name: string;
  filename: string;
  source_path: string;
  uploaded_at: string;
}

export interface ModelMeta {
  id: number;
  name: string;
  version: string;
  trained_at: string;
  metrics_json: string;
}

export interface Experiment {
  id: number;
  model_id: number | null;
  dataset_id: number | null;
  params_json: string;
  metrics_json: string;
  run_at: string;
}

export interface PredictRequest {
  zone: string;
  timestamp: string;
  vehicle_type: string;
}

export interface PredictResponse {
  zone: string;
  timestamp: string;
  vehicle_type: string;
  predicted_demand: number;
  confidence_interval?: [number, number];
}

export interface RebalanceRequest {
  zone?: string;
  timestamp?: string;
  vehicle_type: string;
}

export interface RebalanceSuggestion {
  from_zone: string;
  to_zone: string;
  vehicle_type: string;
  count: number;
  priority: string;
}

export interface RebalanceResponse {
  suggestions: RebalanceSuggestion[];
  timestamp: string;
}

export interface MetricsResponse {
  model_id: number;
  model_name: string;
  version: string;
  trained_at: string;
  metrics: Record<string, unknown>;
}

export interface ForecastInsightCard {
  executive_summary: string;
  model_reliability: string;
  future_trend: string;
  near_term_forecast: string;
  peak_hours: string;
  overnight_demand: string;
  recommended_action: string;
}

export interface AllocationInsightCard {
  executive_summary: string;
  system_status: string;
  shortage_pressure: string;
  donor_supply: string;
  transfer_plan: string;
  recommended_action: string;
}

export interface DashboardInsightCard {
  executive_summary: string;
  network_outlook: string;
  hotspot_summary: string;
  supply_posture: string;
  vehicle_mix: string;
  recommended_action: string;
}

export interface OverviewStatus {
  dataset_loaded: boolean;
  model_loaded: boolean;
  data_source: string;
  model_label?: string | null;
  messages: string[];
  forecast_horizon_hours?: number;
}

export interface OverviewControls {
  zone_options: string[];
  vehicle_options: string[];
  selected_zones: string[];
  selected_vehicle_types: string[];
  forecast_zone: string | null;
  forecast_vehicle_type: string | null;
  near_term_hours: number;
  heatmap_view: string;
  heatmap_timestamp: string | null;
  heatmap_timestamp_options: string[];
  allocation_timestamp: string | null;
  allocation_timestamp_options: string[];
}

export interface HeatmapPoint {
  zone: string;
  vehicle_type: string;
  latitude: number;
  longitude: number;
  demand_value: number;
  available_vehicles: number;
  status: string;
  delta_units: number;
  priority: string;
  recommendation: string;
  insight: string;
}

export interface HeatmapTableRow {
  zone: string;
  vehicle_type: string;
  demand_value: number;
  available_vehicles: number;
}

export interface ForecastSeriesRow {
  timestamp: string;
  value: number;
  series: string;
}

export interface HourlyProfileRow {
  hour: number;
  value: number;
  series: string;
}

export interface AllocationBalanceRow {
  timestamp: string;
  zone: string;
  vehicle_type: string;
  latitude: number;
  longitude: number;
  available_vehicles: number;
  predicted_demand: number;
  temperature: number;
  precipitation: number;
  wind_speed: number;
  holiday_flag: number;
  current_available: number;
  latitude_current: number;
  longitude_current: number;
  required_units: number;
  shortage_units: number;
  surplus_units: number;
  priority: string;
}

export interface TransferRow {
  from_zone: string;
  to_zone: string;
  vehicle_type: string;
  suggested_units: number;
  priority: string;
  distance_km: number | null;
  predicted_demand: number;
  current_available: number;
}

export interface DashboardKpis {
  total_predicted_demand: number;
  top_zone: string;
  average_hourly_demand: number;
  utilization_proxy: number;
  shortage_zone_count: number;
  surplus_zone_count: number;
}

export interface ZoneDemandRow {
  zone: string;
  vehicle_type: string;
  predicted_demand: number;
}

export interface VehicleMixRow {
  vehicle_type: string;
  predicted_demand: number;
}

export interface DashboardHourlyProfileRow {
  hour: number;
  series: string;
  value: number;
}

export interface MetricsSummary {
  model_label: string;
  model_name: string;
  train_size: number;
  test_size: number;
  trained_at: string | null;
  metrics: {
    mae?: number;
    rmse?: number;
    mape?: number;
    r2?: number;
  };
  benchmark_metrics: {
    mae?: number;
    rmse?: number;
    mape?: number;
    r2?: number;
  };
}

export interface BenchmarkRow {
  model: string;
  mae?: number;
  rmse?: number;
  mape?: number;
  r2?: number;
}

export interface FeatureImportanceRow {
  feature: string;
  importance: number;
}

export interface OverviewResponse {
  status: OverviewStatus;
  map_center: {
    lat: number;
    lon: number;
    zoom: number;
  };
  controls: OverviewControls;
  heatmap: {
    title: string;
    view: string;
    points: HeatmapPoint[];
    table: HeatmapTableRow[];
  };
  forecast: {
    available: boolean;
    insight: ForecastInsightCard | null;
    daily_holdout_series: ForecastSeriesRow[];
    daily_future_series: ForecastSeriesRow[];
    near_term_hourly_series: ForecastSeriesRow[];
    hourly_profile_series: HourlyProfileRow[];
  };
  allocation: {
    available: boolean;
    summary: {
      shortage_zones: number;
      surplus_zones: number;
      recommended_transfers: number;
      timestamp: string | null;
    };
    insight: AllocationInsightCard | null;
    balance_snapshot: AllocationBalanceRow[];
    transfers: TransferRow[];
  };
  metrics: {
    available: boolean;
    message: string;
    summary: MetricsSummary | null;
    benchmark_table: BenchmarkRow[];
    feature_importance: FeatureImportanceRow[];
  };
  dashboard: {
    available: boolean;
    kpis: DashboardKpis;
    insight: DashboardInsightCard | null;
    zone_demand: ZoneDemandRow[];
    vehicle_mix: VehicleMixRow[];
    hourly_profile: DashboardHourlyProfileRow[];
    trend_overview: ForecastSeriesRow[];
  };
}

export interface OverviewQuery {
  horizonHours: number;
  zones?: string[];
  vehicleTypes?: string[];
  forecastZone?: string;
  forecastVehicleType?: string;
  nearTermHours: number;
  heatmapView: string;
  heatmapTimestamp?: string;
  allocationTimestamp?: string;
}

export interface UploadProgress {
  loaded: number;
  total: number;
  percentage: number;
}

export interface TrainingStatus {
  type: 'connected' | 'progress' | 'complete' | 'error';
  job_id?: string;
  progress?: number;
  message?: string;
  metrics?: Record<string, unknown>;
  error?: string;
  timestamp: string;
}

export interface ApiError {
  detail: string;
  status?: number;
}
