import { Paper, Typography } from '@mui/material';

interface StatCardProps {
  label: string;
  value: string;
  tone?: 'teal' | 'amber' | 'blue' | 'red';
  helper?: string;
}

const toneMap = {
  teal: 'rgba(45, 212, 191, 0.10)',
  amber: 'rgba(245, 158, 11, 0.10)',
  blue: 'rgba(96, 165, 250, 0.10)',
  red: 'rgba(248, 113, 113, 0.10)',
};

export function StatCard(props: StatCardProps) {
  const { label, value, tone = 'teal', helper } = props;

  return (
    <Paper
      sx={{
        p: 2,
        backgroundColor: toneMap[tone],
        border: '1px solid rgba(255,255,255,0.06)',
      }}
    >
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      <Typography variant="h4" sx={{ mt: 0.75 }}>
        {value}
      </Typography>
      {helper ? (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75 }}>
          {helper}
        </Typography>
      ) : null}
    </Paper>
  );
}
