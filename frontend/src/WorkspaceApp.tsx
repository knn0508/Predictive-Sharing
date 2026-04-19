import { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Divider,
  LinearProgress,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  MenuItem,
  Paper,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import DashboardRoundedIcon from '@mui/icons-material/DashboardRounded';
import MapRoundedIcon from '@mui/icons-material/MapRounded';
import TimelineRoundedIcon from '@mui/icons-material/TimelineRounded';
import SwapHorizRoundedIcon from '@mui/icons-material/SwapHorizRounded';
import InsightsRoundedIcon from '@mui/icons-material/InsightsRounded';
import UploadFileRoundedIcon from '@mui/icons-material/UploadFileRounded';
import SmartToyRoundedIcon from '@mui/icons-material/SmartToyRounded';
import AutorenewRoundedIcon from '@mui/icons-material/AutorenewRounded';
import RefreshRoundedIcon from '@mui/icons-material/RefreshRounded';
import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom';

import { useDatasets } from './hooks/useDatasets';
import { useExperiments } from './hooks/useExperiments';
import { useModels } from './hooks/useModels';
import { useOverview } from './hooks/useOverview';
import { DashboardPage } from './pages/DashboardPage';
import { HeatmapPage } from './pages/HeatmapPage';
import { ForecastPage } from './pages/ForecastPage';
import { AllocationPage } from './pages/AllocationPage';
import { MetricsPage } from './pages/MetricsPage';
import { api } from './services/api';
import type { OverviewQuery } from './types';
import { formatTimestamp, titleVehicle } from './utils/formatters';

type HealthState = 'checking' | 'online' | 'offline';
type BusyAction = 'upload' | 'synthetic' | 'train' | null;

function defaultFilters(): OverviewQuery {
  return {
    horizonHours: 72,
    nearTermHours: 24,
    heatmapView: 'predicted',
  };
}

function Workspace() {
  const location = useLocation();
  const { datasets, isLoading: datasetsLoading, error: datasetsError, upload, refresh: refreshDatasets } = useDatasets();
  const { models, latestModel, isLoading: modelsLoading, error: modelsError, train, refresh: refreshModels } = useModels();
  const { experiments, isLoading: experimentsLoading, error: experimentsError, refresh: refreshExperiments } = useExperiments();

  const [health, setHealth] = useState<HealthState>('checking');
  const [healthMessage, setHealthMessage] = useState('Checking backend connection...');
  const [busyAction, setBusyAction] = useState<BusyAction>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [datasetName, setDatasetName] = useState('baku_operator_upload');
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | ''>('');
  const [trainingModel, setTrainingModel] = useState('random_forest');
  const [syntheticHistoryDays, setSyntheticHistoryDays] = useState(60);
  const [syntheticSeed, setSyntheticSeed] = useState(52);
  const [filters, setFilters] = useState<OverviewQuery>(defaultFilters);

  const { overview, isLoading: overviewLoading, error: overviewError, refresh: refreshOverview } = useOverview(filters);

  useEffect(() => {
    if (!selectedDatasetId && datasets.length > 0) {
      setSelectedDatasetId(datasets[0].id);
    }
  }, [datasets, selectedDatasetId]);

  useEffect(() => {
    let active = true;

    api
      .healthCheck()
      .then(() => {
        if (!active) {
          return;
        }
        setHealth('online');
        setHealthMessage('Backend is online and the full operator workspace is ready.');
      })
      .catch(() => {
        if (!active) {
          return;
        }
        setHealth('offline');
        setHealthMessage('Backend is offline. Start FastAPI to unlock live map, forecast, allocation, and metrics data.');
      });

    return () => {
      active = false;
    };
  }, []);

  async function refreshEverything() {
    await Promise.all([refreshDatasets(), refreshModels(), refreshExperiments(), refreshOverview()]);
  }

  async function handleUpload() {
    if (!selectedFile) {
      return;
    }

    setBusyAction('upload');
    setFeedback(null);
    try {
      const dataset = await upload(selectedFile, datasetName);
      setSelectedDatasetId(dataset.id);
      setFeedback(`Dataset "${dataset.name}" uploaded successfully.`);
      await refreshEverything();
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : 'Upload failed.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleGenerateSynthetic() {
    setBusyAction('synthetic');
    setFeedback(null);
    try {
      const dataset = await api.generateSyntheticDataset(syntheticHistoryDays, syntheticSeed);
      setSelectedDatasetId(dataset.id);
      setFeedback(`Synthetic dataset "${dataset.name}" generated successfully.`);
      await refreshEverything();
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : 'Synthetic generation failed.');
    } finally {
      setBusyAction(null);
    }
  }

  async function handleTrain() {
    if (!selectedDatasetId) {
      return;
    }

    setBusyAction('train');
    setFeedback(null);
    try {
      const model = await train(selectedDatasetId, trainingModel);
      setFeedback(`Model "${model.name}" trained successfully at ${formatTimestamp(model.trained_at)}.`);
      await refreshEverything();
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : 'Training failed.');
    } finally {
      setBusyAction(null);
    }
  }

  const zoneOptions = overview?.controls.zone_options ?? [];
  const vehicleOptions = overview?.controls.vehicle_options ?? [];
  const selectedZones = overview?.controls.selected_zones ?? [];
  const selectedVehicleTypes = overview?.controls.selected_vehicle_types ?? [];
  const forecastZone = overview?.controls.forecast_zone ?? '';
  const forecastVehicleType = overview?.controls.forecast_vehicle_type ?? '';
  const heatmapTimestampOptions = overview?.controls.heatmap_timestamp_options ?? [];
  const allocationTimestampOptions = overview?.controls.allocation_timestamp_options ?? [];

  const navItems = [
    { path: '/dashboard', label: 'Dashboard', icon: <DashboardRoundedIcon fontSize="small" /> },
    { path: '/heatmap', label: 'Heatmap', icon: <MapRoundedIcon fontSize="small" /> },
    { path: '/forecast', label: 'Forecast', icon: <TimelineRoundedIcon fontSize="small" /> },
    { path: '/allocation', label: 'Allocation', icon: <SwapHorizRoundedIcon fontSize="small" /> },
    { path: '/metrics', label: 'Metrics', icon: <InsightsRoundedIcon fontSize="small" /> },
  ];

  return (
    <Box
      sx={{
        minHeight: '100vh',
        background:
          'radial-gradient(circle at top left, rgba(45, 212, 191, 0.12), transparent 26%), radial-gradient(circle at top right, rgba(245, 158, 11, 0.12), transparent 22%), linear-gradient(180deg, #07111a 0%, #091521 100%)',
      }}
    >
      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: '1fr', lg: '330px minmax(0, 1fr)' },
          minHeight: '100vh',
        }}
      >
        <Box
          component="aside"
          sx={{
            borderRight: { lg: '1px solid rgba(45, 212, 191, 0.12)' },
            backgroundColor: 'rgba(5, 11, 18, 0.82)',
            backdropFilter: 'blur(14px)',
            p: 3,
          }}
        >
          <Stack spacing={3}>
            <Box>
              <Typography variant="overline" sx={{ color: 'primary.main', letterSpacing: '0.18em' }}>
                Baku Predictive Sharing
              </Typography>
              <Typography variant="h5" sx={{ mt: 0.75 }}>
                Operator workspace
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Full-stack control room for heatmaps, forecasts, rebalancing, and model monitoring.
              </Typography>
            </Box>

            <Stack direction="row" spacing={1} flexWrap="wrap">
              <Chip
                label={health === 'online' ? 'API online' : health === 'offline' ? 'API offline' : 'Checking API'}
                color={health === 'online' ? 'success' : health === 'offline' ? 'warning' : 'default'}
              />
              <Chip label={`${datasets.length} datasets`} variant="outlined" />
              <Chip label={`${models.length} models`} variant="outlined" />
              <Chip label={`${experiments.length} experiments`} variant="outlined" />
            </Stack>

            <Alert severity={health === 'online' ? 'success' : health === 'offline' ? 'warning' : 'info'}>
              {healthMessage}
            </Alert>

            <List sx={{ p: 0 }}>
              {navItems.map((item) => (
                <ListItemButton
                  key={item.path}
                  component={NavLink}
                  to={item.path}
                  selected={location.pathname === item.path}
                  sx={{
                    borderRadius: 3,
                    mb: 0.75,
                    '&.active': {
                      backgroundColor: 'rgba(45, 212, 191, 0.12)',
                    },
                  }}
                >
                  <ListItemIcon sx={{ minWidth: 36, color: 'inherit' }}>{item.icon}</ListItemIcon>
                  <ListItemText primary={item.label} />
                </ListItemButton>
              ))}
            </List>

            <Paper sx={{ p: 2.25, backgroundColor: 'rgba(10, 18, 28, 0.92)' }}>
              <Stack spacing={2}>
                <Typography variant="subtitle1">Filters</Typography>
                <TextField
                  select
                  label="Zones"
                  value={selectedZones}
                  SelectProps={{ multiple: true, renderValue: (selected) => (selected as string[]).join(', ') }}
                  onChange={(event) =>
                    setFilters((current) => ({
                      ...current,
                      zones:
                        typeof event.target.value === 'string' ? event.target.value.split(',') : event.target.value,
                    }))
                  }
                  size="small"
                >
                  {zoneOptions.map((zone) => (
                    <MenuItem key={zone} value={zone}>
                      {zone}
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  label="Vehicle types"
                  value={selectedVehicleTypes}
                  SelectProps={{
                    multiple: true,
                    renderValue: (selected) => (selected as string[]).map(titleVehicle).join(', '),
                  }}
                  onChange={(event) =>
                    setFilters((current) => ({
                      ...current,
                      vehicleTypes:
                        typeof event.target.value === 'string' ? event.target.value.split(',') : event.target.value,
                    }))
                  }
                  size="small"
                >
                  {vehicleOptions.map((vehicleType) => (
                    <MenuItem key={vehicleType} value={vehicleType}>
                      {titleVehicle(vehicleType)}
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  label="Forecast focus zone"
                  value={forecastZone}
                  onChange={(event) => setFilters((current) => ({ ...current, forecastZone: event.target.value }))}
                  size="small"
                >
                  {selectedZones.map((zone) => (
                    <MenuItem key={zone} value={zone}>
                      {zone}
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  label="Forecast focus vehicle"
                  value={forecastVehicleType}
                  onChange={(event) =>
                    setFilters((current) => ({ ...current, forecastVehicleType: event.target.value }))
                  }
                  size="small"
                >
                  {selectedVehicleTypes.map((vehicleType) => (
                    <MenuItem key={vehicleType} value={vehicleType}>
                      {titleVehicle(vehicleType)}
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  label="Forecast horizon"
                  value={filters.horizonHours}
                  onChange={(event) =>
                    setFilters((current) => ({ ...current, horizonHours: Number(event.target.value) }))
                  }
                  size="small"
                >
                  {[24, 48, 72, 96, 168].map((value) => (
                    <MenuItem key={value} value={value}>
                      {value} hours
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  label="Near-term chart window"
                  value={filters.nearTermHours}
                  onChange={(event) =>
                    setFilters((current) => ({ ...current, nearTermHours: Number(event.target.value) }))
                  }
                  size="small"
                >
                  {[24, 36, 48, 72].map((value) => (
                    <MenuItem key={value} value={value}>
                      {value} hours
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  label="Heatmap view"
                  value={overview?.controls.heatmap_view ?? filters.heatmapView}
                  onChange={(event) => setFilters((current) => ({ ...current, heatmapView: event.target.value }))}
                  size="small"
                >
                  <MenuItem value="predicted">Predicted</MenuItem>
                  <MenuItem value="observed">Observed</MenuItem>
                </TextField>

                <TextField
                  select
                  label="Heatmap snapshot"
                  value={overview?.controls.heatmap_timestamp ?? ''}
                  onChange={(event) =>
                    setFilters((current) => ({ ...current, heatmapTimestamp: event.target.value }))
                  }
                  size="small"
                >
                  {heatmapTimestampOptions.map((value) => (
                    <MenuItem key={value} value={value}>
                      {formatTimestamp(value)}
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  label="Allocation snapshot"
                  value={overview?.controls.allocation_timestamp ?? ''}
                  onChange={(event) =>
                    setFilters((current) => ({ ...current, allocationTimestamp: event.target.value }))
                  }
                  size="small"
                >
                  {allocationTimestampOptions.map((value) => (
                    <MenuItem key={value} value={value}>
                      {formatTimestamp(value)}
                    </MenuItem>
                  ))}
                </TextField>

                <Button startIcon={<RefreshRoundedIcon />} variant="outlined" onClick={() => void refreshEverything()}>
                  Refresh analytics
                </Button>
              </Stack>
            </Paper>

            <Paper sx={{ p: 2.25, backgroundColor: 'rgba(10, 18, 28, 0.92)' }}>
              <Stack spacing={2}>
                <Typography variant="subtitle1">Data and Training</Typography>
                <TextField
                  label="Dataset name"
                  size="small"
                  value={datasetName}
                  onChange={(event) => setDatasetName(event.target.value)}
                />
                <Button variant="outlined" component="label" startIcon={<UploadFileRoundedIcon />}>
                  Choose CSV
                  <input
                    hidden
                    type="file"
                    accept=".csv,.xlsx,.xls"
                    onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)}
                  />
                </Button>
                {selectedFile ? (
                  <Typography variant="caption" color="text.secondary">
                    Selected: {selectedFile.name}
                  </Typography>
                ) : null}
                <Button
                  variant="contained"
                  disabled={!selectedFile || busyAction === 'upload'}
                  onClick={() => void handleUpload()}
                >
                  {busyAction === 'upload' ? 'Uploading...' : 'Upload dataset'}
                </Button>

                <Divider />

                <TextField
                  label="Synthetic history days"
                  size="small"
                  type="number"
                  value={syntheticHistoryDays}
                  onChange={(event) => setSyntheticHistoryDays(Number(event.target.value))}
                />
                <TextField
                  label="Synthetic seed"
                  size="small"
                  type="number"
                  value={syntheticSeed}
                  onChange={(event) => setSyntheticSeed(Number(event.target.value))}
                />
                <Button
                  variant="outlined"
                  color="secondary"
                  startIcon={<SmartToyRoundedIcon />}
                  disabled={busyAction === 'synthetic'}
                  onClick={() => void handleGenerateSynthetic()}
                >
                  {busyAction === 'synthetic' ? 'Generating...' : 'Generate synthetic Baku data'}
                </Button>

                <Divider />

                <TextField
                  select
                  label="Training dataset"
                  size="small"
                  value={selectedDatasetId}
                  onChange={(event) => setSelectedDatasetId(Number(event.target.value))}
                >
                  {datasets.map((dataset) => (
                    <MenuItem key={dataset.id} value={dataset.id}>
                      {dataset.name}
                    </MenuItem>
                  ))}
                </TextField>
                <TextField
                  select
                  label="Model"
                  size="small"
                  value={trainingModel}
                  onChange={(event) => setTrainingModel(event.target.value)}
                >
                  <MenuItem value="random_forest">Random Forest</MenuItem>
                  <MenuItem value="xgboost">XGBoost</MenuItem>
                  <MenuItem value="lightgbm">LightGBM</MenuItem>
                </TextField>
                <Button
                  variant="contained"
                  color="secondary"
                  startIcon={<AutorenewRoundedIcon />}
                  disabled={!selectedDatasetId || busyAction === 'train'}
                  onClick={() => void handleTrain()}
                >
                  {busyAction === 'train' ? 'Training...' : 'Train model'}
                </Button>

                {datasetsLoading || modelsLoading || experimentsLoading ? <LinearProgress /> : null}
                {datasetsError ? <Alert severity="error">{datasetsError}</Alert> : null}
                {modelsError ? <Alert severity="error">{modelsError}</Alert> : null}
                {experimentsError ? <Alert severity="error">{experimentsError}</Alert> : null}
                {feedback ? <Alert severity="info">{feedback}</Alert> : null}
              </Stack>
            </Paper>
          </Stack>
        </Box>

        <Box component="main" sx={{ p: { xs: 2, md: 3.5 } }}>
          <Stack spacing={3}>
            <Paper
              sx={{
                p: { xs: 2.5, md: 3 },
                background: 'linear-gradient(135deg, rgba(14, 24, 36, 0.96) 0%, rgba(12, 31, 43, 0.92) 100%)',
                border: '1px solid rgba(45, 212, 191, 0.16)',
              }}
            >
              <Stack spacing={2}>
                <Stack direction={{ xs: 'column', md: 'row' }} justifyContent="space-between" spacing={2}>
                  <Box>
                    <Typography variant="overline" sx={{ color: 'primary.main', letterSpacing: '0.18em' }}>
                      {navItems.find((item) => item.path === location.pathname)?.label ?? 'Dashboard'}
                    </Typography>
                    <Typography variant="h3" sx={{ mt: 1 }}>
                      Baku micromobility intelligence
                    </Typography>
                    <Typography variant="body1" color="text.secondary" sx={{ mt: 1.25, maxWidth: 900 }}>
                      Full-stack operator workspace with spatial demand views, forecast interpretation, rebalancing
                      recommendations, and model governance.
                    </Typography>
                  </Box>

                  <Stack direction="row" spacing={1} flexWrap="wrap" alignItems="flex-start">
                    <Chip
                      label={overview?.status.data_source ? `Data: ${overview.status.data_source}` : 'Data unavailable'}
                      variant="outlined"
                    />
                    <Chip label={latestModel ? `Latest model: ${latestModel.name}` : 'No trained model'} color="primary" />
                    {overview?.status.model_loaded ? (
                      <Chip label="Forecast ready" color="success" />
                    ) : (
                      <Chip label="Forecast locked" color="warning" />
                    )}
                  </Stack>
                </Stack>

                {overview?.status.messages?.map((message, index) => (
                  <Alert key={`${message}-${index}`} severity="warning">
                    {message}
                  </Alert>
                ))}
              </Stack>
            </Paper>

            {overviewLoading ? (
              <Paper sx={{ p: 4, display: 'grid', placeItems: 'center', minHeight: 240 }}>
                <Stack spacing={2} alignItems="center">
                  <CircularProgress />
                  <Typography variant="body2" color="text.secondary">
                    Loading operator analytics...
                  </Typography>
                </Stack>
              </Paper>
            ) : overviewError ? (
              <Alert severity="error">{overviewError}</Alert>
            ) : overview ? (
              <Routes>
                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="/dashboard" element={<DashboardPage overview={overview} />} />
                <Route path="/heatmap" element={<HeatmapPage overview={overview} />} />
                <Route path="/forecast" element={<ForecastPage overview={overview} />} />
                <Route path="/allocation" element={<AllocationPage overview={overview} />} />
                <Route
                  path="/metrics"
                  element={<MetricsPage overview={overview} models={models} experiments={experiments} />}
                />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            ) : (
              <Alert severity="info">
                No overview payload is available yet. Generate synthetic data or upload a dataset to get started.
              </Alert>
            )}
          </Stack>
        </Box>
      </Box>
    </Box>
  );
}

export default function WorkspaceApp() {
  return (
    <BrowserRouter>
      <Workspace />
    </BrowserRouter>
  );
}
