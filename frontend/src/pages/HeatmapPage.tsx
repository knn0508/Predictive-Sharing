import { Box, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material';

import { BakuDemandMap } from '../components/BakuDemandMap';
import { SectionCard } from '../components/SectionCard';
import type { OverviewResponse } from '../types';
import { formatNumber, titleVehicle } from '../utils/formatters';

interface HeatmapPageProps {
  overview: OverviewResponse;
}

export function HeatmapPage(props: HeatmapPageProps) {
  const { overview } = props;
  const topPoints = overview.heatmap.points
    .slice()
    .sort((left, right) => right.demand_value - left.demand_value)
    .slice(0, 5);

  return (
    <Box sx={{ display: 'grid', gap: 3 }}>
      <SectionCard title={overview.heatmap.title} subtitle="Map-first zone intelligence for current demand risk and supply posture.">
        <BakuDemandMap points={overview.heatmap.points} view={overview.heatmap.view} />
      </SectionCard>

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '0.72fr 1.28fr' } }}>
        <SectionCard title="Priority Zones" subtitle="Highest demand points in the selected snapshot.">
          <Box sx={{ display: 'grid', gap: 1.5 }}>
            {topPoints.map((point) => (
              <Box
                key={`${point.zone}-${point.vehicle_type}`}
                sx={{
                  p: 1.5,
                  borderRadius: 3,
                  backgroundColor: 'rgba(45, 212, 191, 0.06)',
                  border: '1px solid rgba(45, 212, 191, 0.12)',
                }}
              >
                <Typography variant="subtitle2">
                  {point.zone} — {titleVehicle(point.vehicle_type)}
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mt: 0.45 }}>
                  Demand {formatNumber(point.demand_value)} | Available {formatNumber(point.available_vehicles)} | {point.status}
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mt: 0.45 }}>
                  {point.recommendation}
                </Typography>
              </Box>
            ))}
            {topPoints.length === 0 ? (
              <Typography variant="body2" color="text.secondary">
                No zone highlights are available for the current snapshot.
              </Typography>
            ) : null}
          </Box>
        </SectionCard>

        <SectionCard title="Heatmap Table" subtitle="Zone-level snapshot for operations review and export-ready reading.">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Zone</TableCell>
                <TableCell>Vehicle type</TableCell>
                <TableCell>Demand</TableCell>
                <TableCell>Available</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {overview.heatmap.table.map((row) => (
                <TableRow key={`${row.zone}-${row.vehicle_type}`}>
                  <TableCell>{row.zone}</TableCell>
                  <TableCell>{titleVehicle(row.vehicle_type)}</TableCell>
                  <TableCell>{formatNumber(row.demand_value, 0)}</TableCell>
                  <TableCell>{formatNumber(row.available_vehicles, 0)}</TableCell>
                </TableRow>
              ))}
              {overview.heatmap.table.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4}>No heatmap rows are available for the current selection.</TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </SectionCard>
      </Box>
    </Box>
  );
}
