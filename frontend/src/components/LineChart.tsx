import { Box, Chip, Stack, Typography } from '@mui/material';

import { chartColor, formatNumber, formatTimeLabel } from '../utils/formatters';

export interface LineChartDatum {
  series: string;
  x: string | number;
  y: number;
}

interface LineChartProps {
  data: LineChartDatum[];
  xType: 'time' | 'number';
  height?: number;
  emptyMessage?: string;
}

function formatXAxisLabel(value: string | number, xType: 'time' | 'number'): string {
  if (xType === 'number') {
    return typeof value === 'number' ? `${String(value).padStart(2, '0')}:00` : String(value);
  }

  if (typeof value !== 'string') {
    return String(value);
  }

  return value.includes('T') ? formatTimeLabel(value) : value;
}

export function LineChart(props: LineChartProps) {
  const { data, xType, height = 320, emptyMessage = 'No series available for the current selection.' } = props;

  if (data.length === 0) {
    return (
      <Box
        sx={{
          minHeight: height,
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

  const width = 980;
  const chartHeight = 360;
  const margin = { top: 24, right: 24, bottom: 56, left: 54 };
  const innerWidth = width - margin.left - margin.right;
  const innerHeight = chartHeight - margin.top - margin.bottom;

  const normalized = data
    .map((point) => ({
      ...point,
      xValue:
        xType === 'number'
          ? Number(point.x)
          : new Date(typeof point.x === 'string' ? point.x : String(point.x)).getTime(),
    }))
    .filter((point) => Number.isFinite(point.xValue) && Number.isFinite(point.y));

  if (normalized.length === 0) {
    return (
      <Box
        sx={{
          minHeight: height,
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

  const xMin = Math.min(...normalized.map((point) => point.xValue));
  const xMax = Math.max(...normalized.map((point) => point.xValue));
  const yMax = Math.max(...normalized.map((point) => point.y), 1);
  const xRange = xMax - xMin || 1;
  const yRange = yMax || 1;

  const grouped = new Map<string, typeof normalized>();
  normalized.forEach((point) => {
    const bucket = grouped.get(point.series) ?? [];
    bucket.push(point);
    grouped.set(point.series, bucket);
  });

  const tickValues = Array.from({ length: 5 }, (_, index) => (yMax / 4) * index).reverse();
  const sortedTicks = normalized.slice().sort((left, right) => left.xValue - right.xValue);
  const xTicks = sortedTicks.filter((_, index, array) => {
    if (array.length <= 5) {
      return true;
    }
    const stride = Math.max(1, Math.floor(array.length / 5));
    return index === 0 || index === array.length - 1 || index % stride === 0;
  });

  return (
    <Stack spacing={2}>
      <Box sx={{ borderRadius: 3, backgroundColor: 'rgba(6, 12, 20, 0.84)', p: 1.5, overflowX: 'auto' }}>
        <svg viewBox={`0 0 ${width} ${chartHeight}`} style={{ width: '100%', height }}>
          {tickValues.map((value) => {
            const y = margin.top + (1 - value / yRange) * innerHeight;
            return (
              <g key={value}>
                <line
                  x1={margin.left}
                  y1={y}
                  x2={width - margin.right}
                  y2={y}
                  stroke="rgba(148,163,184,0.16)"
                  strokeWidth="1"
                />
                <text x={margin.left - 10} y={y + 4} fill="#94a3b8" fontSize="12" textAnchor="end">
                  {formatNumber(value, value < 10 ? 1 : 0)}
                </text>
              </g>
            );
          })}

          <line
            x1={margin.left}
            y1={margin.top + innerHeight}
            x2={width - margin.right}
            y2={margin.top + innerHeight}
            stroke="rgba(148,163,184,0.20)"
            strokeWidth="1.4"
          />

          {Array.from(grouped.entries()).map(([series, seriesPoints], index) => {
            const sortedPoints = seriesPoints.slice().sort((left, right) => left.xValue - right.xValue);
            const path = sortedPoints
              .map((point, pointIndex) => {
                const x = margin.left + ((point.xValue - xMin) / xRange) * innerWidth;
                const y = margin.top + (1 - point.y / yRange) * innerHeight;
                return `${pointIndex === 0 ? 'M' : 'L'} ${x.toFixed(2)} ${y.toFixed(2)}`;
              })
              .join(' ');

            return (
              <path
                key={series}
                d={path}
                fill="none"
                stroke={chartColor(index)}
                strokeWidth="3"
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            );
          })}

          {xTicks.map((tick, index) => {
            const x = margin.left + ((tick.xValue - xMin) / xRange) * innerWidth;
            return (
              <text
                key={`${String(tick.x)}-${index}`}
                x={x}
                y={chartHeight - 18}
                fill="#94a3b8"
                fontSize="12"
                textAnchor="middle"
              >
                {formatXAxisLabel(tick.x, xType)}
              </text>
            );
          })}
        </svg>
      </Box>

      <Stack direction="row" spacing={1} flexWrap="wrap">
        {Array.from(grouped.keys()).map((series, index) => (
          <Chip
            key={series}
            label={series}
            size="small"
            sx={{
              borderColor: chartColor(index),
              color: 'text.primary',
            }}
            variant="outlined"
          />
        ))}
      </Stack>
    </Stack>
  );
}
