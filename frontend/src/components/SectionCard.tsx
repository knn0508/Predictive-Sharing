import type { ReactNode } from 'react';
import { Box, Card, CardContent, Typography } from '@mui/material';

interface SectionCardProps {
  title: string;
  subtitle?: string;
  children: ReactNode;
}

export function SectionCard(props: SectionCardProps) {
  const { title, subtitle, children } = props;

  return (
    <Card
      sx={{
        background: 'linear-gradient(180deg, rgba(16,26,38,0.97) 0%, rgba(8,15,24,0.98) 100%)',
        border: '1px solid rgba(45, 212, 191, 0.16)',
        boxShadow: '0 22px 48px rgba(0,0,0,0.28)',
      }}
    >
      <CardContent sx={{ p: 3 }}>
        <Box sx={{ display: 'grid', gap: 2.25 }}>
          <Box>
            <Typography variant="h6">{title}</Typography>
            {subtitle ? (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75 }}>
                {subtitle}
              </Typography>
            ) : null}
          </Box>
          {children}
        </Box>
      </CardContent>
    </Card>
  );
}
