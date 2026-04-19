import { useEffect, useState, type ReactNode } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Container,
  Divider,
  LinearProgress,
  MenuItem,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material';

import { useDatasets } from './hooks/useDatasets';
import { useExperiments } from './hooks/useExperiments';
import { useModels } from './hooks/useModels';
import { api } from './services/api';
import type { MetricsResponse, PredictResponse, RebalanceResponse } from './types';

type HealthState = 'checking' | 'online' | 'offline';

function asObject(value: unknown): Record<string, unknown> {
  return typeof value === 'object' && value !== null ? (value as Record<string, unknown>) : {};
}

function parseMetricsJson(raw: string): Record<string, unknown> {
  try {
    return asObject(JSON.parse(raw));
  } catch {
    return {};
  }
}

function metricValue(metrics: Record<string, unknown>, key: string): string {
  const holdout = asObject(metrics.metrics);
  const value = holdout[key];
  return typeof value === 'number' ? value.toFixed(2) : 'N/A';
}

function prettyTimestamp(value: string): string {
  const timestamp = new Date(value);
  return Number.isNaN(timestamp.getTime()) ? value : timestamp.toLocaleString();
}

function defaultDateTimeLocal(): string {
  const now = new Date();
  now.setHours(now.getHours() + 1, 0, 0, 0);
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

function SectionCard(props: { title: string; subtitle?: string; children: ReactNode }) {
  const { title, subtitle, children } = props;

  return (
    <Card
      sx={{
        background: 'linear-gradient(180deg, rgba(20,33,48,0.96) 0%, rgba(10,18,28,0.98) 100%)',
        border: '1px solid rgba(45, 212, 191, 0.18)',
        boxShadow: '0 16px 40px rgba(0, 0, 0, 0.28)',
      }}
    >
      <CardContent>
        <Stack spacing={2}>
          <Box>
            <Typography variant="h6">{title}</Typography>
            {subtitle ? (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                {subtitle}
              </Typography>
            ) : null}
          </Box>
          {children}
        </Stack>
      </CardContent>
    </Card>
  );
}

export default function App() {
  const { datasets, isLoading: datasetsLoading, error: datasetsError, upload, refresh: refreshDatasets } = useDatasets();
  const { models, latestModel, isLoading: modelsLoading, error: modelsError, train } = useModels();
  const { experiments, isLoading: experimentsLoading, error: experimentsError } = useExperiments();

  const [health, setHealth] = useState<HealthState>('checking');
  const [healthMessage, setHealthMessage] = useState('Checking backend connection...');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [datasetName, setDatasetName] = useState('baku_operator_upload');
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | ''>('');
  const [trainingModel, setTrainingModel] = useState('random_forest');
  const [trainingFeedback, setTrainingFeedback] = useState<string | null>(null);
  const [predictionForm, setPredictionForm] = useState({
    zone: '28 May',
    timestamp: defaultDateTimeLocal(),
    vehicleType: 'scooter',
  });
  const [prediction, setPrediction] = useState<PredictResponse | null>(null);
  const [predictionError, setPredictionError] = useState<string | null>(null);
  const [rebalanceForm, setRebalanceForm] = useState({
    timestamp: defaultDateTimeLocal(),
    vehicleType: 'scooter',
  });
  const [rebalance, setRebalance] = useState<RebalanceResponse | null>(null);
  const [rebalanceError, setRebalanceError] = useState<string | null>(null);
  const [metricsSnapshot, setMetricsSnapshot] = useState<MetricsResponse | null>(null);
  const [actionBusy, setActionBusy] = useState<'upload' | 'train' | 'predict' | 'rebalance' | null>(null);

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
        setHealthMessage('Backend is reachable and ready for API calls.');
      })
      .catch(() => {
        if (!active) {
          return;
        }
        setHealth('offline');
        setHealthMessage('Backend is offline. The frontend can open, but live API actions will fail until FastAPI is running.');
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!latestModel) {
      setMetricsSnapshot(null);
      return;
    }

    api
      .getMetrics(latestModel.id)
      .then(setMetricsSnapshot)
      .catch(() => {
        setMetricsSnapshot(null);
      });
  }, [latestModel]);

  async function handleUpload() {
    if (!selectedFile) {
      return;
    }

    setActionBusy('upload');
    setTrainingFeedback(null);
    try {
      const dataset = await upload(selectedFile, datasetName);
      setSelectedDatasetId(dataset.id);
      setTrainingFeedback(`Dataset "${dataset.name}" uploaded successfully.`);
      await refreshDatasets();
    } catch (error) {
      setTrainingFeedback(error instanceof Error ? error.message : 'Upload failed.');
    } finally {
      setActionBusy(null);
    }
  }

  async function handleTrain() {
    if (!selectedDatasetId) {
      return;
    }

    setActionBusy('train');
    setTrainingFeedback(null);
    try {
      const model = await train(selectedDatasetId, trainingModel);
      setTrainingFeedback(`Model "${model.name}" trained successfully at ${prettyTimestamp(model.trained_at)}.`);
      const latestMetrics = await api.getMetrics(model.id);
      setMetricsSnapshot(latestMetrics);
    } catch (error) {
      setTrainingFeedback(error instanceof Error ? error.message : 'Training failed.');
    } finally {
      setActionBusy(null);
    }
  }

  async function handlePredict() {
    setActionBusy('predict');
    setPredictionError(null);
    try {
      const result = await api.predict({
        zone: predictionForm.zone,
        timestamp: predictionForm.timestamp,
        vehicle_type: predictionForm.vehicleType,
      });
      setPrediction(result);
    } catch (error) {
      setPrediction(null);
      setPredictionError(error instanceof Error ? error.message : 'Prediction failed.');
    } finally {
      setActionBusy(null);
    }
  }

  async function handleRebalance() {
    setActionBusy('rebalance');
    setRebalanceError(null);
    try {
      const result = await api.getRebalanceSuggestions({
        timestamp: rebalanceForm.timestamp,
        vehicle_type: rebalanceForm.vehicleType,
      });
      setRebalance(result);
    } catch (error) {
      setRebalance(null);
      setRebalanceError(error instanceof Error ? error.message : 'Rebalancing failed.');
    } finally {
      setActionBusy(null);
    }
  }

  const latestModelMetrics = latestModel ? parseMetricsJson(latestModel.metrics_json) : {};

  return (
    <Box
      sx={{
        minHeight: '100vh',
        py: 5,
        background:
          'radial-gradient(circle at top left, rgba(45, 212, 191, 0.16), transparent 28%), radial-gradient(circle at top right, rgba(245, 158, 11, 0.14), transparent 24%), linear-gradient(180deg, #07111a 0%, #091521 100%)',
      }}
    >
      <Container maxWidth="xl">
        <Stack spacing={4}>
          <Paper
            sx={{
              p: { xs: 3, md: 4 },
              background: 'linear-gradient(135deg, rgba(14, 24, 36, 0.96) 0%, rgba(12, 31, 43, 0.92) 100%)',
              border: '1px solid rgba(45, 212, 191, 0.16)',
            }}
          >
            <Stack spacing={2}>
              <Stack direction={{ xs: 'column', md: 'row' }} justifyContent="space-between" spacing={2}>
                <Box>
                  <Typography variant="overline" sx={{ color: 'primary.main', letterSpacing: '0.18em' }}>
                    Baku Operator Console
                  </Typography>
                  <Typography variant="h3" sx={{ mt: 1 }}>
                    Predictive sharing control room
                  </Typography>
                  <Typography variant="body1" color="text.secondary" sx={{ mt: 1.5, maxWidth: 820 }}>
                    This frontend scaffold connects to the FastAPI layer for dataset upload, model training, demand prediction,
                    and rebalancing operations. It is designed as the next-stage operator workspace beyond the current Streamlit MVP.
                  </Typography>
                </Box>
                <Stack direction="row" spacing={1} flexWrap="wrap" alignItems="flex-start">
                  <Chip label={health === 'online' ? 'API online' : health === 'offline' ? 'API offline' : 'Checking API'} color={health === 'online' ? 'success' : health === 'offline' ? 'warning' : 'default'} />
                  <Chip label={`${datasets.length} datasets`} variant="outlined" />
                  <Chip label={`${models.length} models`} variant="outlined" />
                  <Chip label={`${experiments.length} experiments`} variant="outlined" />
                </Stack>
              </Stack>
              <Alert severity={health === 'online' ? 'success' : health === 'offline' ? 'warning' : 'info'}>{healthMessage}</Alert>
            </Stack>
          </Paper>

          <Box
            sx={{
              display: 'grid',
              gap: 3,
              gridTemplateColumns: { xs: '1fr', lg: '1.15fr 0.85fr' },
            }}
          >
            <Stack spacing={3}>
              <SectionCard title="Dataset Intake" subtitle="Upload a validated CSV so operators can train against fresh demand history.">
                <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
                  <TextField label="Dataset name" value={datasetName} onChange={(event) => setDatasetName(event.target.value)} fullWidth />
                  <Button variant="outlined" component="label">
                    Choose CSV
                    <input
                      hidden
                      type="file"
                      accept=".csv"
                      onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)}
                    />
                  </Button>
                  <Button variant="contained" onClick={handleUpload} disabled={!selectedFile || actionBusy === 'upload'}>
                    {actionBusy === 'upload' ? 'Uploading...' : 'Upload'}
                  </Button>
                </Stack>
                {selectedFile ? (
                  <Typography variant="body2" color="text.secondary">
                    Selected file: {selectedFile.name}
                  </Typography>
                ) : null}
                {datasetsError ? <Alert severity="error">{datasetsError}</Alert> : null}
                {trainingFeedback ? <Alert severity="info">{trainingFeedback}</Alert> : null}
                <Divider />
                {datasetsLoading ? <LinearProgress /> : null}
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Name</TableCell>
                      <TableCell>Filename</TableCell>
                      <TableCell>Uploaded</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {datasets.slice(0, 5).map((dataset) => (
                      <TableRow key={dataset.id} hover>
                        <TableCell>{dataset.name}</TableCell>
                        <TableCell>{dataset.filename}</TableCell>
                        <TableCell>{prettyTimestamp(dataset.uploaded_at)}</TableCell>
                      </TableRow>
                    ))}
                    {datasets.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={3}>No datasets loaded yet.</TableCell>
                      </TableRow>
                    ) : null}
                  </TableBody>
                </Table>
              </SectionCard>

              <SectionCard title="Train Model" subtitle="Launch a new training run against the selected dataset from the backend API.">
                <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
                  <TextField
                    select
                    label="Dataset"
                    value={selectedDatasetId}
                    onChange={(event) => setSelectedDatasetId(Number(event.target.value))}
                    fullWidth
                  >
                    {datasets.map((dataset) => (
                      <MenuItem key={dataset.id} value={dataset.id}>
                        {dataset.name}
                      </MenuItem>
                    ))}
                  </TextField>
                  <TextField select label="Model" value={trainingModel} onChange={(event) => setTrainingModel(event.target.value)} fullWidth>
                    <MenuItem value="random_forest">Random Forest</MenuItem>
                    <MenuItem value="xgboost">XGBoost</MenuItem>
                    <MenuItem value="lightgbm">LightGBM</MenuItem>
                  </TextField>
                  <Button variant="contained" color="secondary" onClick={handleTrain} disabled={!selectedDatasetId || actionBusy === 'train'}>
                    {actionBusy === 'train' ? 'Training...' : 'Train'}
                  </Button>
                </Stack>
                {modelsError ? <Alert severity="error">{modelsError}</Alert> : null}
                {modelsLoading ? <LinearProgress /> : null}
                {latestModel ? (
                  <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5} flexWrap="wrap">
                    <Chip label={`Latest model: ${latestModel.name}`} color="primary" />
                    <Chip label={`Trained: ${prettyTimestamp(latestModel.trained_at)}`} variant="outlined" />
                    <Chip label={`MAE ${metricValue(latestModelMetrics, 'mae')}`} variant="outlined" />
                    <Chip label={`RMSE ${metricValue(latestModelMetrics, 'rmse')}`} variant="outlined" />
                    <Chip label={`R² ${metricValue(latestModelMetrics, 'r2')}`} variant="outlined" />
                  </Stack>
                ) : (
                  <Typography variant="body2" color="text.secondary">
                    No trained model is available yet.
                  </Typography>
                )}
              </SectionCard>

              <SectionCard title="Live Operations" subtitle="Run a quick prediction or ask for a rebalancing recommendation from the backend.">
                <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', xl: '1fr 1fr' } }}>
                  <Stack spacing={2}>
                    <Typography variant="subtitle1">Single-zone prediction</Typography>
                    <TextField
                      label="Zone"
                      value={predictionForm.zone}
                      onChange={(event) => setPredictionForm((current) => ({ ...current, zone: event.target.value }))}
                    />
                    <TextField
                      label="Timestamp"
                      type="datetime-local"
                      value={predictionForm.timestamp}
                      onChange={(event) => setPredictionForm((current) => ({ ...current, timestamp: event.target.value }))}
                      InputLabelProps={{ shrink: true }}
                    />
                    <TextField
                      select
                      label="Vehicle type"
                      value={predictionForm.vehicleType}
                      onChange={(event) => setPredictionForm((current) => ({ ...current, vehicleType: event.target.value }))}
                    >
                      <MenuItem value="scooter">Scooter</MenuItem>
                      <MenuItem value="bike">Bike</MenuItem>
                    </TextField>
                    <Button variant="contained" onClick={handlePredict} disabled={actionBusy === 'predict'}>
                      {actionBusy === 'predict' ? 'Predicting...' : 'Predict demand'}
                    </Button>
                    {predictionError ? <Alert severity="error">{predictionError}</Alert> : null}
                    {prediction ? (
                      <Paper sx={{ p: 2, backgroundColor: 'rgba(45, 212, 191, 0.08)' }}>
                        <Typography variant="subtitle2">Predicted demand</Typography>
                        <Typography variant="h4" sx={{ mt: 1 }}>
                          {prediction.predicted_demand.toFixed(1)}
                        </Typography>
                        <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                          {prediction.zone} · {prediction.vehicle_type} · {prettyTimestamp(prediction.timestamp)}
                        </Typography>
                      </Paper>
                    ) : null}
                  </Stack>

                  <Stack spacing={2}>
                    <Typography variant="subtitle1">Rebalancing snapshot</Typography>
                    <TextField
                      label="Timestamp"
                      type="datetime-local"
                      value={rebalanceForm.timestamp}
                      onChange={(event) => setRebalanceForm((current) => ({ ...current, timestamp: event.target.value }))}
                      InputLabelProps={{ shrink: true }}
                    />
                    <TextField
                      select
                      label="Vehicle type"
                      value={rebalanceForm.vehicleType}
                      onChange={(event) => setRebalanceForm((current) => ({ ...current, vehicleType: event.target.value }))}
                    >
                      <MenuItem value="scooter">Scooter</MenuItem>
                      <MenuItem value="bike">Bike</MenuItem>
                    </TextField>
                    <Button variant="contained" color="secondary" onClick={handleRebalance} disabled={actionBusy === 'rebalance'}>
                      {actionBusy === 'rebalance' ? 'Calculating...' : 'Build rebalancing plan'}
                    </Button>
                    {rebalanceError ? <Alert severity="error">{rebalanceError}</Alert> : null}
                    <Table size="small">
                      <TableHead>
                        <TableRow>
                          <TableCell>From</TableCell>
                          <TableCell>To</TableCell>
                          <TableCell>Units</TableCell>
                          <TableCell>Priority</TableCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {rebalance?.suggestions.slice(0, 6).map((suggestion, index) => (
                          <TableRow key={`${suggestion.from_zone}-${suggestion.to_zone}-${index}`}>
                            <TableCell>{suggestion.from_zone}</TableCell>
                            <TableCell>{suggestion.to_zone}</TableCell>
                            <TableCell>{suggestion.count}</TableCell>
                            <TableCell sx={{ textTransform: 'capitalize' }}>{suggestion.priority}</TableCell>
                          </TableRow>
                        ))}
                        {!rebalance || rebalance.suggestions.length === 0 ? (
                          <TableRow>
                            <TableCell colSpan={4}>No rebalancing suggestions loaded yet.</TableCell>
                          </TableRow>
                        ) : null}
                      </TableBody>
                    </Table>
                  </Stack>
                </Box>
              </SectionCard>
            </Stack>

            <Stack spacing={3}>
              <SectionCard title="Operational Snapshot" subtitle="A compact readout of the latest backend state for operators and reviewers.">
                <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))' }}>
                  <Paper sx={{ p: 2, backgroundColor: 'rgba(45, 212, 191, 0.08)' }}>
                    <Typography variant="caption" color="text.secondary">
                      Datasets
                    </Typography>
                    <Typography variant="h5">{datasets.length}</Typography>
                  </Paper>
                  <Paper sx={{ p: 2, backgroundColor: 'rgba(245, 158, 11, 0.10)' }}>
                    <Typography variant="caption" color="text.secondary">
                      Models
                    </Typography>
                    <Typography variant="h5">{models.length}</Typography>
                  </Paper>
                  <Paper sx={{ p: 2, backgroundColor: 'rgba(59, 130, 246, 0.10)' }}>
                    <Typography variant="caption" color="text.secondary">
                      Experiments
                    </Typography>
                    <Typography variant="h5">{experiments.length}</Typography>
                  </Paper>
                </Box>
                {metricsSnapshot ? (
                  <Stack spacing={1}>
                    <Typography variant="subtitle1">Latest metrics</Typography>
                    <Stack direction="row" spacing={1} flexWrap="wrap">
                      <Chip label={`MAE ${metricValue(metricsSnapshot.metrics, 'mae')}`} />
                      <Chip label={`RMSE ${metricValue(metricsSnapshot.metrics, 'rmse')}`} />
                      <Chip label={`MAPE ${metricValue(metricsSnapshot.metrics, 'mape')}`} />
                      <Chip label={`R² ${metricValue(metricsSnapshot.metrics, 'r2')}`} />
                    </Stack>
                  </Stack>
                ) : (
                  <Typography variant="body2" color="text.secondary">
                    Metrics will appear here after the first successful training run.
                  </Typography>
                )}
              </SectionCard>

              <SectionCard title="Experiment Feed" subtitle="Recent training runs pulled from the backend experiment tracker.">
                {experimentsError ? <Alert severity="error">{experimentsError}</Alert> : null}
                {experimentsLoading ? <LinearProgress /> : null}
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>ID</TableCell>
                      <TableCell>Model</TableCell>
                      <TableCell>Dataset</TableCell>
                      <TableCell>Run at</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {experiments.slice(0, 6).map((experiment) => (
                      <TableRow key={experiment.id}>
                        <TableCell>{experiment.id}</TableCell>
                        <TableCell>{experiment.model_id ?? 'N/A'}</TableCell>
                        <TableCell>{experiment.dataset_id ?? 'N/A'}</TableCell>
                        <TableCell>{prettyTimestamp(experiment.run_at)}</TableCell>
                      </TableRow>
                    ))}
                    {experiments.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={4}>No experiments logged yet.</TableCell>
                      </TableRow>
                    ) : null}
                  </TableBody>
                </Table>
              </SectionCard>
            </Stack>
          </Box>
        </Stack>
      </Container>
    </Box>
  );
}
