import { Box } from '@mui/material';

import { InsightCard } from '../components/InsightCard';
import { LineChart, type LineChartDatum } from '../components/LineChart';
import { SectionCard } from '../components/SectionCard';
import type { ForecastInsightCard, OverviewResponse } from '../types';

interface ForecastPageProps {
  overview: OverviewResponse;
}

function buildInsightBullets(insight: ForecastInsightCard) {
  return [
    { label: 'Model reliability', value: insight.model_reliability },
    { label: 'Future trend', value: insight.future_trend },
    { label: 'Near-term forecast', value: insight.near_term_forecast },
    { label: 'Peak hours', value: insight.peak_hours },
    { label: 'Overnight demand', value: insight.overnight_demand },
    { label: 'Recommended action', value: insight.recommended_action },
  ];
}

function toTimeSeries(rows: { timestamp: string; value: number; series: string }[]): LineChartDatum[] {
  return rows.map((row) => ({ series: row.series, x: row.timestamp, y: row.value }));
}

function toHourlySeries(rows: { hour: number; value: number; series: string }[]): LineChartDatum[] {
  return rows.map((row) => ({ series: row.series, x: row.hour, y: row.value }));
}

export function ForecastPage(props: ForecastPageProps) {
  const { overview } = props;
  const insight = overview.forecast.insight;

  return (
    <Box sx={{ display: 'grid', gap: 3 }}>
      {insight ? (
        <InsightCard
          title="Key Insights"
          executiveSummary={insight.executive_summary}
          bullets={buildInsightBullets(insight)}
          accentLabel={`${overview.controls.forecast_zone} — ${overview.controls.forecast_vehicle_type}`}
        />
      ) : null}

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '1fr 1fr' } }}>
        <SectionCard title="Daily Holdout Evaluation" subtitle="Actual vs predicted on the held-out validation period.">
          <LineChart data={toTimeSeries(overview.forecast.daily_holdout_series)} xType="time" emptyMessage="Holdout evaluation is not available yet." />
        </SectionCard>

        <SectionCard title="Daily Future Trend" subtitle="Forecast trend aggregated by day for readability.">
          <LineChart data={toTimeSeries(overview.forecast.daily_future_series)} xType="time" emptyMessage="Future daily trend is not available yet." />
        </SectionCard>
      </Box>

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '1fr 1fr' } }}>
        <SectionCard title="Near-Term Hourly View" subtitle="Recent actuals plus the next forecast window for operator planning.">
          <LineChart data={toTimeSeries(overview.forecast.near_term_hourly_series)} xType="time" emptyMessage="Near-term hourly forecast is not available yet." />
        </SectionCard>

        <SectionCard title="Average Demand By Hour" subtitle="Typical hour-of-day pattern for the selected zone and vehicle type.">
          <LineChart data={toHourlySeries(overview.forecast.hourly_profile_series)} xType="number" emptyMessage="Hourly profile is not available yet." />
        </SectionCard>
      </Box>
    </Box>
  );
}
