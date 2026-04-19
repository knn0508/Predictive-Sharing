import { Box } from '@mui/material';

import { BarList } from '../components/BarList';
import { InsightCard } from '../components/InsightCard';
import { LineChart, type LineChartDatum } from '../components/LineChart';
import { SectionCard } from '../components/SectionCard';
import { StatCard } from '../components/StatCard';
import type { DashboardInsightCard, OverviewResponse } from '../types';
import { formatCompactNumber, formatNumber, formatPercent, sentenceCaseLabel } from '../utils/formatters';

interface DashboardPageProps {
  overview: OverviewResponse;
}

function buildInsightBullets(insight: DashboardInsightCard) {
  return [
    { label: 'Network outlook', value: insight.network_outlook },
    { label: 'Primary hotspot', value: insight.hotspot_summary },
    { label: 'Supply posture', value: insight.supply_posture },
    { label: 'Vehicle mix', value: insight.vehicle_mix },
    { label: 'Recommended action', value: insight.recommended_action },
  ];
}

export function DashboardPage(props: DashboardPageProps) {
  const { overview } = props;
  const insight = overview.dashboard.insight;
  const kpis = overview.dashboard.kpis;

  const trendData: LineChartDatum[] = overview.dashboard.trend_overview.map((row) => ({
    series: row.series,
    x: row.timestamp,
    y: row.value,
  }));

  const hourlyProfileData: LineChartDatum[] = overview.dashboard.hourly_profile.map((row) => ({
    series: row.series,
    x: row.hour,
    y: row.value,
  }));

  const zoneDemand = overview.dashboard.zone_demand
    .map((row) => ({
      label: `${row.zone} — ${row.vehicle_type}`,
      value: row.predicted_demand,
    }))
    .sort((left, right) => right.value - left.value)
    .slice(0, 8);

  const vehicleMix = overview.dashboard.vehicle_mix
    .map((row) => ({
      label: sentenceCaseLabel(row.vehicle_type),
      value: row.predicted_demand,
      color:
        row.vehicle_type === 'scooter'
          ? 'linear-gradient(90deg, #2dd4bf 0%, #14b8a6 100%)'
          : 'linear-gradient(90deg, #f59e0b 0%, #d97706 100%)',
    }))
    .sort((left, right) => right.value - left.value);

  return (
    <Box sx={{ display: 'grid', gap: 3 }}>
      {insight ? (
        <InsightCard
          title="Dashboard Summary"
          executiveSummary={insight.executive_summary}
          bullets={buildInsightBullets(insight)}
          accentLabel={overview.status.model_label ?? undefined}
        />
      ) : null}

      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' } }}>
        <StatCard
          label="Total Predicted Demand"
          value={formatCompactNumber(Number(kpis.total_predicted_demand ?? 0))}
          helper="Across the selected forecast horizon."
        />
        <StatCard
          label="Average Hourly Demand"
          value={formatNumber(Number(kpis.average_hourly_demand ?? 0), 1)}
          tone="amber"
          helper="Network-wide average for the active filters."
        />
        <StatCard
          label="Utilization Proxy"
          value={formatPercent(Number(kpis.utilization_proxy ?? 0) * 100, 0)}
          tone="blue"
          helper="Predicted demand relative to currently available vehicles."
        />
      </Box>

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '1.2fr 0.8fr' } }}>
        <SectionCard title="Demand Trend" subtitle="Near-term network trend for the selected filters.">
          <LineChart data={trendData} xType="time" emptyMessage="No dashboard trend is available yet." />
        </SectionCard>

        <SectionCard title="Network Posture" subtitle="Operational KPIs summarised for the active window.">
          <Box sx={{ display: 'grid', gap: 2 }}>
            <StatCard label="Top Demand Zone" value={String(kpis.top_zone ?? 'N/A')} />
            <StatCard label="Shortage Zones" value={formatNumber(Number(kpis.shortage_zone_count ?? 0))} tone="red" />
            <StatCard label="Surplus Zones" value={formatNumber(Number(kpis.surplus_zone_count ?? 0))} tone="teal" />
          </Box>
        </SectionCard>
      </Box>

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '0.95fr 0.65fr 0.9fr' } }}>
        <SectionCard title="Demand By Zone" subtitle="Highest-load zone and vehicle combinations across the forecast horizon.">
          <BarList data={zoneDemand} />
        </SectionCard>

        <SectionCard title="Vehicle Mix" subtitle="Predicted demand split by fleet type.">
          <BarList data={vehicleMix} />
        </SectionCard>

        <SectionCard title="Average Hourly Pattern" subtitle="Network shape by hour of day for the selected horizon.">
          <LineChart data={hourlyProfileData} xType="number" emptyMessage="No hourly profile is available yet." />
        </SectionCard>
      </Box>
    </Box>
  );
}
