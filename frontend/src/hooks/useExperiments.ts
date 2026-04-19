import { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import type { Experiment, ApiError } from '../types';

interface UseExperimentsResult {
  experiments: Experiment[];
  isLoading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  getDetails: (id: number) => Promise<Experiment & { parameters: Record<string, unknown>; metrics: Record<string, unknown> }>;
}

export function useExperiments(modelId?: number, datasetId?: number): UseExperimentsResult {
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchExperiments = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await api.listExperiments(modelId, datasetId);
      setExperiments(data);
    } catch (err) {
      const apiError = err as { response?: { data?: ApiError } };
      setError(apiError.response?.data?.detail || 'Failed to fetch experiments');
    } finally {
      setIsLoading(false);
    }
  }, [modelId, datasetId]);

  useEffect(() => {
    fetchExperiments();
  }, [fetchExperiments]);

  const getDetails = useCallback(
    async (id: number): Promise<Experiment & { parameters: Record<string, unknown>; metrics: Record<string, unknown> }> => {
      try {
        return await api.getExperimentDetails(id);
      } catch (err) {
        const apiError = err as { response?: { data?: ApiError } };
        throw new Error(apiError.response?.data?.detail || 'Failed to get experiment details');
      }
    },
    []
  );

  return {
    experiments,
    isLoading,
    error,
    refresh: fetchExperiments,
    getDetails,
  };
}