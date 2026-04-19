import { Alert, Box, Chip, Stack, Typography } from '@mui/material';

import { SectionCard } from './SectionCard';

interface InsightBullet {
  label: string;
  value: string;
}

interface InsightCardProps {
  title: string;
  executiveSummary: string;
  bullets: InsightBullet[];
  accentLabel?: string;
}

export function InsightCard(props: InsightCardProps) {
  const { title, executiveSummary, bullets, accentLabel } = props;

  return (
    <SectionCard title={title} subtitle="A one-glance operational readout generated from the active analytics window.">
      <Alert
        severity="info"
        sx={{
          backgroundColor: 'rgba(45, 212, 191, 0.10)',
          border: '1px solid rgba(45, 212, 191, 0.14)',
        }}
      >
        {executiveSummary}
      </Alert>
      {accentLabel ? (
        <Chip
          label={accentLabel}
          sx={{
            width: 'fit-content',
            borderColor: 'rgba(45, 212, 191, 0.28)',
          }}
          variant="outlined"
        />
      ) : null}
      <Stack spacing={1.25}>
        {bullets.map((bullet) => (
          <Box key={bullet.label}>
            <Typography variant="subtitle2" color="primary.main">
              {bullet.label}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.35 }}>
              {bullet.value}
            </Typography>
          </Box>
        ))}
      </Stack>
    </SectionCard>
  );
}
