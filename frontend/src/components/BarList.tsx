import { Box, Stack, Typography } from '@mui/material';

import { formatNumber } from '../utils/formatters';

export interface BarListDatum {
  label: string;
  value: number;
  helper?: string;
  color?: string;
}

interface BarListProps {
  data: BarListDatum[];
  emptyMessage?: string;
}

export function BarList(props: BarListProps) {
  const { data, emptyMessage = 'No values available for the current selection.' } = props;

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
        <Typography variant="body2">{emptyMessage}</Typography>
      </Box>
    );
  }

  const maxValue = Math.max(...data.map((item) => item.value), 1);

  return (
    <Stack spacing={1.4}>
      {data.map((item) => (
        <Box key={`${item.label}-${item.helper ?? ''}`}>
          <Stack direction="row" justifyContent="space-between" spacing={2}>
            <Typography variant="body2">{item.label}</Typography>
            <Typography variant="body2" color="text.secondary">
              {formatNumber(item.value, item.value < 10 ? 1 : 0)}
            </Typography>
          </Stack>
          <Box
            sx={{
              mt: 0.65,
              height: 10,
              borderRadius: 999,
              backgroundColor: 'rgba(148,163,184,0.12)',
              overflow: 'hidden',
            }}
          >
            <Box
              sx={{
                width: `${Math.max((item.value / maxValue) * 100, 4)}%`,
                height: '100%',
                borderRadius: 999,
                background: item.color ?? 'linear-gradient(90deg, #2dd4bf 0%, #14b8a6 100%)',
              }}
            />
          </Box>
          {item.helper ? (
            <Typography variant="caption" color="text.secondary" sx={{ mt: 0.35, display: 'block' }}>
              {item.helper}
            </Typography>
          ) : null}
        </Box>
      ))}
    </Stack>
  );
}
