import { Alert, Box, Table, TableBody, TableCell, TableHead, TableRow } from '@mui/material';

import { BalanceBars } from '../components/BalanceBars';
import { InsightCard } from '../components/InsightCard';
import { SectionCard } from '../components/SectionCard';
import { StatCard } from '../components/StatCard';
import type { AllocationInsightCard, OverviewResponse } from '../types';
import { formatNumber, formatTimestamp, titleVehicle } from '../utils/formatters';

interface AllocationPageProps {
  overview: OverviewResponse;
}

function buildInsightBullets(insight: AllocationInsightCard) {
  return [
    { label: 'System status', value: insight.system_status },
    { label: 'Shortage pressure', value: insight.shortage_pressure },
    { label: 'Donor supply', value: insight.donor_supply },
    { label: 'Transfer plan', value: insight.transfer_plan },
    { label: 'Recommended action', value: insight.recommended_action },
  ];
}

export function AllocationPage(props: AllocationPageProps) {
  const { overview } = props;
  const insight = overview.allocation.insight;
  const summary = overview.allocation.summary;

  const balanceRows = overview.allocation.balance_snapshot
    .map((row) => ({
      label: `${row.zone} — ${titleVehicle(row.vehicle_type)}`,
      shortageUnits: row.shortage_units,
      surplusUnits: row.surplus_units,
      priority: row.priority,
    }))
    .sort(
      (left, right) =>
        Math.max(right.shortageUnits, right.surplusUnits) - Math.max(left.shortageUnits, left.surplusUnits)
    )
    .slice(0, 10);

  return (
    <Box sx={{ display: 'grid', gap: 3 }}>
      {insight ? (
        <InsightCard
          title="Operational Summary"
          executiveSummary={insight.executive_summary}
          bullets={buildInsightBullets(insight)}
          accentLabel={summary.timestamp ? formatTimestamp(summary.timestamp) : undefined}
        />
      ) : null}

      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' } }}>
        <StatCard label="Shortage Zones" value={formatNumber(summary.shortage_zones)} tone="red" />
        <StatCard label="Surplus Zones" value={formatNumber(summary.surplus_zones)} tone="teal" />
        <StatCard
          label="Recommended Transfers"
          value={formatNumber(summary.recommended_transfers)}
          tone="amber"
          helper={summary.timestamp ? `Snapshot ${formatTimestamp(summary.timestamp)}` : undefined}
        />
      </Box>

      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '0.9fr 1.1fr' } }}>
        <SectionCard title="Shortage Vs Surplus" subtitle="Where supply is tight and where donor capacity exists.">
          <BalanceBars data={balanceRows} />
        </SectionCard>

        <SectionCard title="Transfer Recommendations" subtitle="Concrete moves generated from the current forecast snapshot.">
          {overview.allocation.transfers.length === 0 ? (
            <Alert severity="success">
              No urgent transfers are recommended for this snapshot. Supply is balanced or over-covered across the
              selected zones.
            </Alert>
          ) : null}
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>From</TableCell>
                <TableCell>To</TableCell>
                <TableCell>Vehicle type</TableCell>
                <TableCell>Units</TableCell>
                <TableCell>Priority</TableCell>
                <TableCell>Distance</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {overview.allocation.transfers.map((row, index) => (
                <TableRow key={`${row.from_zone}-${row.to_zone}-${index}`}>
                  <TableCell>{row.from_zone}</TableCell>
                  <TableCell>{row.to_zone}</TableCell>
                  <TableCell>{titleVehicle(row.vehicle_type)}</TableCell>
                  <TableCell>{formatNumber(row.suggested_units)}</TableCell>
                  <TableCell>{row.priority}</TableCell>
                  <TableCell>
                    {row.distance_km !== null && row.distance_km !== undefined
                      ? `${Number(row.distance_km).toFixed(1)} km`
                      : 'N/A'}
                  </TableCell>
                </TableRow>
              ))}
              {overview.allocation.transfers.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={6}>No transfers are available for the selected snapshot.</TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </SectionCard>
      </Box>
    </Box>
  );
}
