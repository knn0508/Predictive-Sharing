import axios, { AxiosInstance } from 'axios';
import type {
  User,
  Token,
  Dataset,
  ModelMeta,
  Experiment,
  PredictRequest,
  PredictResponse,
  RebalanceRequest,
  RebalanceResponse,
  MetricsResponse,
  OverviewQuery,
  OverviewResponse,
} from '../types';

const API_BASE_URL = '/api';

class ApiService {
  private client: AxiosInstance;
  private token: string | null = null;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Add auth header interceptor
    this.client.interceptors.request.use((config) => {
      if (this.token) {
        config.headers.Authorization = `Bearer ${this.token}`;
      }
      return config;
    });

    // Load token from localStorage on init
    this.loadToken();
  }

  // Token management
  setToken(token: string) {
    this.token = token;
    localStorage.setItem('token', token);
  }

  clearToken() {
    this.token = null;
    localStorage.removeItem('token');
  }

  loadToken() {
    const stored = localStorage.getItem('token');
    if (stored) {
      this.token = stored;
    }
  }

  getToken(): string | null {
    return this.token;
  }

  // Auth endpoints
  async login(username: string, password: string): Promise<Token> {
    // Using HTTP Basic for login
    const credentials = btoa(`${username}:${password}`);
    const response = await this.client.post<Token>(
      '/auth/login',
      {},
      {
        headers: {
          Authorization: `Basic ${credentials}`,
        },
      }
    );
    this.setToken(response.data.access_token);
    return response.data;
  }

  async register(username: string, password: string, isAdmin: boolean = false): Promise<User> {
    const response = await this.client.post<User>('/auth/register', {
      username,
      password,
      is_admin: isAdmin,
    });
    return response.data;
  }

  // Dataset endpoints
  async uploadDataset(file: File, name?: string): Promise<Dataset> {
    const formData = new FormData();
    formData.append('file', file);
    if (name) {
      formData.append('name', name);
    }

    const response = await this.client.post<Dataset>('/datasets/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  async listDatasets(): Promise<Dataset[]> {
    const response = await this.client.get<Dataset[]>('/datasets/');
    return response.data;
  }

  async generateSyntheticDataset(historyDays: number, seed: number): Promise<Dataset> {
    const formData = new FormData();
    formData.append('history_days', String(historyDays));
    formData.append('seed', String(seed));
    const response = await this.client.post<Dataset>('/datasets/generate-synthetic', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  async getDataset(id: number): Promise<Dataset> {
    const response = await this.client.get<Dataset>(`/datasets/${id}`);
    return response.data;
  }

  async deleteDataset(id: number): Promise<void> {
    await this.client.delete(`/datasets/${id}`);
  }

  // Training endpoints
  async trainModel(datasetId: number, modelName?: string, hyperparams?: Record<string, unknown>): Promise<ModelMeta> {
    const params = new URLSearchParams();
    params.append('dataset_id', datasetId.toString());
    if (modelName) {
      params.append('model_name', modelName);
    }
    if (hyperparams) {
      params.append('hyperparams', JSON.stringify(hyperparams));
    }
    const response = await this.client.post<ModelMeta>(`/train/?${params.toString()}`);
    return response.data;
  }

  async listModels(): Promise<ModelMeta[]> {
    const response = await this.client.get<ModelMeta[]>('/train/');
    return response.data;
  }

  async getModel(id: number): Promise<ModelMeta> {
    const response = await this.client.get<ModelMeta>(`/train/${id}`);
    return response.data;
  }

  // Prediction endpoints
  async predict(request: PredictRequest, modelId?: number): Promise<PredictResponse> {
    const params = modelId ? `?model_id=${modelId}` : '';
    const response = await this.client.post<PredictResponse>(`/predict/${params}`, request);
    return response.data;
  }

  async predictBatch(requests: PredictRequest[], modelId?: number): Promise<PredictResponse[]> {
    const params = modelId ? `?model_id=${modelId}` : '';
    const response = await this.client.post<PredictResponse[]>(`/predict/batch${params}`, requests);
    return response.data;
  }

  // Rebalancing endpoints
  async getRebalanceSuggestions(request: RebalanceRequest): Promise<RebalanceResponse> {
    const response = await this.client.post<RebalanceResponse>('/rebalance/', request);
    return response.data;
  }

  async exportRebalancePlan(request: RebalanceRequest, format: 'csv' | 'json' = 'csv'): Promise<{ content: string; filename: string }> {
    const response = await this.client.post<{ content: string; filename: string }>(
      `/rebalance/export?format=${format}`,
      request
    );
    return response.data;
  }

  // Metrics endpoints
  async getMetrics(modelId?: number): Promise<MetricsResponse> {
    const params = modelId ? `?model_id=${modelId}` : '';
    const response = await this.client.get<MetricsResponse>(`/metrics/${params}`);
    return response.data;
  }

  async getMetricsHistory(limit: number = 10): Promise<MetricsResponse[]> {
    const response = await this.client.get<MetricsResponse[]>(`/metrics/history?limit=${limit}`);
    return response.data;
  }

  async compareModels(modelIds: number[]): Promise<{ models: MetricsResponse[] }> {
    const ids = modelIds.join(',');
    const response = await this.client.get<{ models: MetricsResponse[] }>(`/metrics/compare?model_ids=${ids}`);
    return response.data;
  }

  // Experiment endpoints
  async listExperiments(modelId?: number, datasetId?: number): Promise<Experiment[]> {
    const params = new URLSearchParams();
    if (modelId) params.append('model_id', modelId.toString());
    if (datasetId) params.append('dataset_id', datasetId.toString());
    const query = params.toString() ? `?${params.toString()}` : '';
    const response = await this.client.get<Experiment[]>(`/experiments/${query}`);
    return response.data;
  }

  async getExperiment(id: number): Promise<Experiment> {
    const response = await this.client.get<Experiment>(`/experiments/${id}`);
    return response.data;
  }

  async getExperimentDetails(id: number): Promise<Experiment & { parameters: Record<string, unknown>; metrics: Record<string, unknown> }> {
    const response = await this.client.get(`/experiments/${id}/details`);
    return response.data;
  }

  async getOverview(query: OverviewQuery): Promise<OverviewResponse> {
    const params = new URLSearchParams();
    params.append('horizon_hours', String(query.horizonHours));
    params.append('near_term_hours', String(query.nearTermHours));
    params.append('heatmap_view', query.heatmapView);
    if (query.zones && query.zones.length > 0) {
      params.append('zones', query.zones.join(','));
    }
    if (query.vehicleTypes && query.vehicleTypes.length > 0) {
      params.append('vehicle_types', query.vehicleTypes.join(','));
    }
    if (query.forecastZone) {
      params.append('forecast_zone', query.forecastZone);
    }
    if (query.forecastVehicleType) {
      params.append('forecast_vehicle_type', query.forecastVehicleType);
    }
    if (query.heatmapTimestamp) {
      params.append('heatmap_timestamp', query.heatmapTimestamp);
    }
    if (query.allocationTimestamp) {
      params.append('allocation_timestamp', query.allocationTimestamp);
    }

    const response = await this.client.get<OverviewResponse>(`/overview/?${params.toString()}`);
    return response.data;
  }

  // Health check
  async healthCheck(): Promise<{ status: string }> {
    const response = await this.client.get('/health');
    return response.data;
  }
}

// Export singleton instance
export const api = new ApiService();

// WebSocket service for real-time updates
export class WebSocketService {
  private ws: WebSocket | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;

  connect(onMessage: (data: unknown) => void, onConnect?: () => void, onError?: (error: Event) => void): void {
    const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/training`;

    this.ws = new WebSocket(wsUrl);

    this.ws.onopen = () => {
      console.log('WebSocket connected');
      this.reconnectAttempts = 0;
      onConnect?.();
    };

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        onMessage(data);
      } catch (e) {
        console.error('Failed to parse WebSocket message:', e);
      }
    };

    this.ws.onerror = (error) => {
      console.error('WebSocket error:', error);
      onError?.(error);
    };

    this.ws.onclose = () => {
      console.log('WebSocket disconnected');
      this.attemptReconnect(onMessage, onConnect, onError);
    };
  }

  private attemptReconnect(
    onMessage: (data: unknown) => void,
    onConnect?: () => void,
    onError?: (error: Event) => void
  ): void {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      console.log(`Reconnecting... attempt ${this.reconnectAttempts}`);
      setTimeout(() => {
        this.connect(onMessage, onConnect, onError);
      }, this.reconnectDelay * this.reconnectAttempts);
    }
  }

  disconnect(): void {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }

  send(data: unknown): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }

  subscribeToJob(jobId: string): void {
    this.send({ action: 'subscribe', job_id: jobId });
  }
}

export const wsService = new WebSocketService();
