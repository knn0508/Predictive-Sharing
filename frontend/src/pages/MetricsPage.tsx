import { Box, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material';

import { BarList } from '../components/BarList';
import { SectionCard } from '../components/SectionCard';
import { StatCard } from '../components/StatCard';
import type { Experiment, MetricsSummary, ModelMeta, OverviewResponse } from '../types';
import { formatNumber, formatTimestamp, sentenceCaseLabel } from '../utils/formatters';

interface MetricsPageProps {
  overview: OverviewResponse;
  models: ModelMeta[];
  experiments: Experiment[];
}

function metricRow(summary: MetricsSummary | null, key: keyof MetricsSummary['metrics']) {
  if (!summary) {
    return 'N/A';
  }

  const value = summary.metrics[key];
  return typeof value === 'number' ? formatNumber(value, 2) : 'N/A';
}

export function MetricsPage(props: MetricsPageProps) {
  const { overview, models, experiments } = props;
  const summary = overview.metrics.summary;

  const featureImportance = overview.metrics.feature_importance
    .map((row) => ({
      label: sentenceCaseLabel(row.feature),
      value: row.importance,
    }))
    .sort((left, right) => right.value - left.value)
    .slice(0, 12);

  return (
    <Box sx={{ display: 'grid', gap: 3 }}>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: 'repeat(4, 1fr)' } }}>
        <StatCard label="Model" value={summary?.model_label ?? 'Unavailable'} />
        <StatCard label="MAE" value={metricRow(summary, 'mae')} tone="amber" />
        <StatCard label="RMSE" value={metricRow(summary, 'rmse')} tone="blue" />
        <StatCard label="R²" value={metricRow(summary, 'r2')} tone="teal" />
      </Box>

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '0.82fr 1.18fr' } }}>
        <SectionCard title="Feature Importance" subtitle="Most influential inputs from the latest trained artifact.">
          <BarList data={featureImportance} emptyMessage="Feature importance will appear after a successful training run." />
        </SectionCard>

        <SectionCard title="Benchmark Metrics" subtitle={overview.metrics.message}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Model</TableCell>
                <TableCell>MAE</TableCell>
                <TableCell>RMSE</TableCell>
                <TableCell>MAPE</TableCell>
                <TableCell>R²</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {overview.metrics.benchmark_table.map((row) => (
                <TableRow key={String(row.model)}>
                  <TableCell>{String(row.model)}</TableCell>
                  <TableCell>{typeof row.mae === 'number' ? formatNumber(row.mae, 2) : 'N/A'}</TableCell>
                  <TableCell>{typeof row.rmse === 'number' ? formatNumber(row.rmse, 2) : 'N/A'}</TableCell>
                  <TableCell>{typeof row.mape === 'number' ? formatNumber(row.mape, 2) : 'N/A'}</TableCell>
                  <TableCell>{typeof row.r2 === 'number' ? formatNumber(row.r2, 2) : 'N/A'}</TableCell>
                </TableRow>
              ))}
              {overview.metrics.benchmark_table.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5}>No benchmark table is available yet.</TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </SectionCard>
      </Box>

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '0.75fr 1.25fr' } }}>
        <SectionCard title="Model Catalog" subtitle="Saved models currently registered in the backend catalog.">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Name</TableCell>
                <TableCell>Version</TableCell>
                <TableCell>Trained</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {models.slice(0, 10).map((model) => (
                <TableRow key={model.id}>
                  <TableCell>{model.name}</TableCell>
                  <TableCell>{model.version}</TableCell>
                  <TableCell>{formatTimestamp(model.trained_at)}</TableCell>
                </TableRow>
              ))}
              {models.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={3}>No saved models were found.</TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </SectionCard>

        <SectionCard title="Recent Experiments" subtitle="Training runs captured by the backend experiment tracker.">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>ID</TableCell>
                <TableCell>Model</TableCell>
                <TableCell>Dataset</TableCell>
                <TableCell>Run At</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {experiments.slice(0, 10).map((experiment) => (
                <TableRow key={experiment.id}>
                  <TableCell>{experiment.id}</TableCell>
                  <TableCell>{experiment.model_id ?? 'N/A'}</TableCell>
                  <TableCell>{experiment.dataset_id ?? 'N/A'}</TableCell>
                  <TableCell>{formatTimestamp(experiment.run_at)}</TableCell>
                </TableRow>
              ))}
              {experiments.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4}>
                    <Typography variant="body2">No experiments are available yet.</Typography>
                  </TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </SectionCard>
      </Box>
    </Box>
  );
}
