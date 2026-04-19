import { Box, Stack, Typography } from '@mui/material';

import { formatNumber, statusColor } from '../utils/formatters';

export interface BalanceBarDatum {
  label: string;
  shortageUnits: number;
  surplusUnits: number;
  priority?: string;
}

interface BalanceBarsProps {
  data: BalanceBarDatum[];
}

export function BalanceBars(props: BalanceBarsProps) {
  const { data } = props;

  if (data.length === 0) {
    return (
      <Box
        sx={{
          minHeight: 180,
          display: 'grid',
          placeItems: 'center',
          border: '1px dashed rgba(148,163,184,0.28)',
          borderRadius: 3,
          color: 'text.secondary',
        }}
      >
        <Typography variant="body2">No allocation balance rows are available for the current snapshot.</Typography>
      </Box>
    );
  }

  const maxValue = Math.max(...data.map((row) => Math.max(row.shortageUnits, row.surplusUnits)), 1);

  return (
    <Stack spacing={1.35}>
      {data.map((row) => (
        <Box key={row.label}>
          <Stack direction="row" justifyContent="space-between" spacing={2}>
            <Typography variant="body2">{row.label}</Typography>
            <Typography variant="caption" color="text.secondary">
              shortage {formatNumber(row.shortageUnits)} | surplus {formatNumber(row.surplusUnits)}
            </Typography>
          </Stack>
          <Box sx={{ mt: 0.7, display: 'grid', gridTemplateColumns: '1fr 2px 1fr', alignItems: 'center', gap: 1 }}>
            <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
              <Box
                sx={{
                  width: `${(row.shortageUnits / maxValue) * 100}%`,
                  minWidth: row.shortageUnits > 0 ? 8 : 0,
                  height: 10,
                  borderRadius: 999,
                  backgroundColor: statusColor('under'),
                }}
              />
            </Box>
            <Box sx={{ height: 18, backgroundColor: 'rgba(148,163,184,0.22)' }} />
            <Box>
              <Box
                sx={{
                  width: `${(row.surplusUnits / maxValue) * 100}%`,
                  minWidth: row.surplusUnits > 0 ? 8 : 0,
                  height: 10,
                  borderRadius: 999,
                  backgroundColor: statusColor('over'),
                }}
              />
            </Box>
          </Box>
          {row.priority ? (
            <Typography variant="caption" color="text.secondary" sx={{ mt: 0.3, display: 'block' }}>
              Priority: {row.priority}
            </Typography>
          ) : null}
        </Box>
      ))}
    </Stack>
  );
}
