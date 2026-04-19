import { useState } from 'react';
import { Box, Chip, Paper, Stack, Typography } from '@mui/material';

import type { HeatmapPoint } from '../types';
import { formatNumber, statusColor, titleVehicle } from '../utils/formatters';

interface BakuDemandMapProps {
  points: HeatmapPoint[];
  view: string;
}

function projectPoint(
  latitude: number,
  longitude: number,
  bounds: { minLat: number; maxLat: number; minLon: number; maxLon: number }
) {
  const xPadding = 90;
  const yPadding = 72;
  const width = 820;
  const height = 420;
  const x =
    xPadding + ((longitude - bounds.minLon) / Math.max(bounds.maxLon - bounds.minLon, 0.0001)) * width;
  const y =
    yPadding + (1 - (latitude - bounds.minLat) / Math.max(bounds.maxLat - bounds.minLat, 0.0001)) * height;
  return { x, y };
}

export function BakuDemandMap(props: BakuDemandMapProps) {
  const { points, view } = props;
  const [activeIndex, setActiveIndex] = useState(0);

  if (points.length === 0) {
    return (
      <Box
        sx={{
          minHeight: 420,
          display: 'grid',
          placeItems: 'center',
          borderRadius: 3,
          border: '1px dashed rgba(148,163,184,0.28)',
          color: 'text.secondary',
        }}
      >
        <Typography variant="body2">No heatmap points are available for the current filters.</Typography>
      </Box>
    );
  }

  const demandMax = Math.max(...points.map((point) => point.demand_value), 1);
  const bounds = {
    minLat: Math.min(...points.map((point) => point.latitude)) - 0.02,
    maxLat: Math.max(...points.map((point) => point.latitude)) + 0.02,
    minLon: Math.min(...points.map((point) => point.longitude)) - 0.04,
    maxLon: Math.max(...points.map((point) => point.longitude)) + 0.04,
  };
  const activePoint = points[Math.min(activeIndex, points.length - 1)];

  return (
    <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', xl: '1.45fr 0.8fr' } }}>
      <Box
        sx={{
          borderRadius: 4,
          overflow: 'hidden',
          background: 'linear-gradient(180deg, rgba(7,17,26,1) 0%, rgba(5,13,21,1) 100%)',
          border: '1px solid rgba(45, 212, 191, 0.14)',
        }}
      >
        <svg viewBox="0 0 1000 560" style={{ width: '100%', height: 460, display: 'block' }}>
          <defs>
            <linearGradient id="seaGlow" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#10263a" />
              <stop offset="100%" stopColor="#08131e" />
            </linearGradient>
            <radialGradient id="shorelineGlow" cx="50%" cy="40%" r="70%">
              <stop offset="0%" stopColor="rgba(45, 212, 191, 0.16)" />
              <stop offset="100%" stopColor="rgba(45, 212, 191, 0)" />
            </radialGradient>
          </defs>

          <rect x="0" y="0" width="1000" height="560" fill="url(#seaGlow)" />
          <rect x="0" y="0" width="1000" height="560" fill="url(#shorelineGlow)" />

          <path
            d="M110 460 C210 405, 240 300, 322 270 C410 238, 510 258, 600 214 C688 172, 742 120, 880 98 L1000 0 L1000 560 L0 560 L0 484 C44 476, 75 474, 110 460 Z"
            fill="rgba(16, 32, 25, 0.92)"
            stroke="rgba(45, 212, 191, 0.16)"
            strokeWidth="2"
          />

          {Array.from({ length: 6 }).map((_, index) => (
            <line
              key={`grid-y-${index}`}
              x1="80"
              y1={92 + index * 72}
              x2="920"
              y2={92 + index * 72}
              stroke="rgba(148,163,184,0.10)"
              strokeWidth="1"
            />
          ))}

          {points.map((point, index) => {
            const { x, y } = projectPoint(point.latitude, point.longitude, bounds);
            const radius = 10 + (point.demand_value / demandMax) * 24;
            return (
              <g key={`${point.zone}-${point.vehicle_type}-${index}`}>
                <circle
                  cx={x}
                  cy={y}
                  r={radius}
                  fill={statusColor(point.status)}
                  fillOpacity={0.22}
                  stroke={statusColor(point.status)}
                  strokeWidth={index === activeIndex ? 4 : 2}
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => setActiveIndex(index)}
                  style={{ cursor: 'pointer' }}
                >
                  <title>{`${point.zone} — ${titleVehicle(point.vehicle_type)} | ${point.recommendation}`}</title>
                </circle>
                <circle
                  cx={x}
                  cy={y}
                  r={4}
                  fill="#f8fafc"
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => setActiveIndex(index)}
                  style={{ cursor: 'pointer' }}
                />
              </g>
            );
          })}

          <text x="88" y="54" fill="#e2e8f0" fontSize="22" fontWeight="600">
            Baku Spatial Demand View
          </text>
          <text x="88" y="80" fill="#94a3b8" fontSize="13">
            Real zone coordinates projected into a Baku operations canvas
          </text>
        </svg>
      </Box>

      <Stack spacing={2}>
        <Paper sx={{ p: 2.25, backgroundColor: 'rgba(8, 15, 24, 0.94)', border: '1px solid rgba(45, 212, 191, 0.14)' }}>
          <Stack spacing={1.25}>
            <Stack direction="row" spacing={1} flexWrap="wrap">
              <Chip label={view === 'predicted' ? 'Predicted demand view' : 'Observed demand view'} color="primary" />
              <Chip label={activePoint.status} variant="outlined" />
            </Stack>
            <Box>
              <Typography variant="h6">{activePoint.zone}</Typography>
              <Typography variant="body2" color="text.secondary">
                {titleVehicle(activePoint.vehicle_type)}
              </Typography>
            </Box>
            <Box>
              <Typography variant="subtitle2" color="primary.main">
                {view === 'predicted' ? 'Predicted demand' : 'Observed demand'}
              </Typography>
              <Typography variant="h4">{formatNumber(activePoint.demand_value, 0)}</Typography>
            </Box>
            <Typography variant="body2" color="text.secondary">
              Available vehicles: {formatNumber(activePoint.available_vehicles)}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Operational status: {activePoint.status}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Recommendation: {activePoint.recommendation}
            </Typography>
          </Stack>
        </Paper>

        <Paper sx={{ p: 2.25, backgroundColor: 'rgba(8, 15, 24, 0.94)', border: '1px solid rgba(45, 212, 191, 0.14)' }}>
          <Typography variant="subtitle1">Map legend</Typography>
          <Stack spacing={1} sx={{ mt: 1.25 }}>
            <Typography variant="body2" color="text.secondary">
              Red circles highlight shortage risk and likely operator attention.
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Green circles indicate surplus supply that can support rebalancing.
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Circle size scales with demand intensity for the selected snapshot.
            </Typography>
          </Stack>
        </Paper>
      </Stack>
    </Box>
  );
}
