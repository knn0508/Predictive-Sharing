import { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import type { ModelMeta, MetricsResponse, ApiError } from '../types';

interface UseModelsResult {
  models: ModelMeta[];
  latestModel: ModelMeta | null;
  isLoading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  train: (datasetId: number, modelName?: string, hyperparams?: Record<string, unknown>) => Promise<ModelMeta>;
  getMetrics: (modelId?: number) => Promise<MetricsResponse>;
}

export function useModels(): UseModelsResult {
  const [models, setModels] = useState<ModelMeta[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchModels = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await api.listModels();
      setModels(data);
    } catch (err) {
      const apiError = err as { response?: { data?: ApiError } };
      setError(apiError.response?.data?.detail || 'Failed to fetch models');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchModels();
  }, [fetchModels]);

  const train = useCallback(
    async (datasetId: number, modelName?: string, hyperparams?: Record<string, unknown>): Promise<ModelMeta> => {
      setIsLoading(true);
      setError(null);
      try {
        const model = await api.trainModel(datasetId, modelName, hyperparams);
        setModels((prev) => [model, ...prev]);
        return model;
      } catch (err) {
        const apiError = err as { response?: { data?: ApiError } };
        setError(apiError.response?.data?.detail || 'Training failed');
        throw err;
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  const getMetrics = useCallback(async (modelId?: number): Promise<MetricsResponse> => {
    try {
      return await api.getMetrics(modelId);
    } catch (err) {
      const apiError = err as { response?: { data?: ApiError } };
      throw new Error(apiError.response?.data?.detail || 'Failed to get metrics');
    }
  }, []);

  const latestModel = models.length > 0 ? models[0] : null;

  return {
    models,
    latestModel,
    isLoading,
    error,
    refresh: fetchModels,
    train,
    getMetrics,
  };
}