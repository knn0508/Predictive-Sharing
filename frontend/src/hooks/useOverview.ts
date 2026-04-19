import { useEffect, useState } from 'react';

import { api } from '../services/api';
import type { ApiError, OverviewQuery, OverviewResponse } from '../types';

interface UseOverviewResult {
  overview: OverviewResponse | null;
  isLoading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

export function useOverview(query: OverviewQuery): UseOverviewResult {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function fetchOverview() {
    setIsLoading(true);
    setError(null);

    try {
      const response = await api.getOverview(query);
      setOverview(response);
    } catch (err) {
      const apiError = err as { response?: { data?: ApiError } };
      setError(apiError.response?.data?.detail || 'Failed to load overview analytics');
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void fetchOverview();
  }, [
    query.horizonHours,
    query.nearTermHours,
    query.heatmapView,
    query.heatmapTimestamp,
    query.allocationTimestamp,
    query.forecastZone,
    query.forecastVehicleType,
    JSON.stringify(query.zones ?? []),
    JSON.stringify(query.vehicleTypes ?? []),
  ]);

  return {
    overview,
    isLoading,
    error,
    refresh: fetchOverview,
  };
}
