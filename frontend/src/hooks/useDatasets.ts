import { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import type { Dataset, ApiError } from '../types';

interface UseDatasetsResult {
  datasets: Dataset[];
  isLoading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  upload: (file: File, name?: string) => Promise<Dataset>;
  remove: (id: number) => Promise<void>;
}

export function useDatasets(): UseDatasetsResult {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchDatasets = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await api.listDatasets();
      setDatasets(data);
    } catch (err) {
      const apiError = err as { response?: { data?: ApiError } };
      setError(apiError.response?.data?.detail || 'Failed to fetch datasets');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDatasets();
  }, [fetchDatasets]);

  const upload = useCallback(async (file: File, name?: string): Promise<Dataset> => {
    setIsLoading(true);
    setError(null);
    try {
      const dataset = await api.uploadDataset(file, name);
      setDatasets((prev) => [dataset, ...prev]);
      return dataset;
    } catch (err) {
      const apiError = err as { response?: { data?: ApiError } };
      setError(apiError.response?.data?.detail || 'Upload failed');
      throw err;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const remove = useCallback(async (id: number): Promise<void> => {
    setIsLoading(true);
    setError(null);
    try {
      await api.deleteDataset(id);
      setDatasets((prev) => prev.filter((d) => d.id !== id));
    } catch (err) {
      const apiError = err as { response?: { data?: ApiError } };
      setError(apiError.response?.data?.detail || 'Delete failed');
      throw err;
    } finally {
      setIsLoading(false);
    }
  }, []);

  return {
    datasets,
    isLoading,
    error,
    refresh: fetchDatasets,
    upload,
    remove,
  };
}