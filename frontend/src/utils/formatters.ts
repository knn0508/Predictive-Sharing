export function formatNumber(value: number | null | undefined, maximumFractionDigits: number = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return 'N/A';
  }

  return new Intl.NumberFormat('en-US', { maximumFractionDigits }).format(value);
}

export function formatCompactNumber(value: number | null | undefined, maximumFractionDigits: number = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return 'N/A';
  }

  return new Intl.NumberFormat('en-US', {
    notation: 'compact',
    maximumFractionDigits,
  }).format(value);
}

export function formatPercent(value: number | null | undefined, digits: number = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return 'N/A';
  }

  return `${value.toFixed(digits)}%`;
}

export function formatTimestamp(
  value: string | null | undefined,
  options: Intl.DateTimeFormatOptions = {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }
): string {
  if (!value) {
    return 'N/A';
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }

  return parsed.toLocaleString('en-US', options);
}

export function formatDateLabel(value: string | number): string {
  if (typeof value === 'number') {
    return `${String(value).padStart(2, '0')}:00`;
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }

  return parsed.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });
}

export function formatTimeLabel(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }

  return parsed.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function titleVehicle(vehicleType: string): string {
  return vehicleType.trim().toLowerCase() === 'bike' ? 'Bikes' : 'Scooters';
}

export function sentenceCaseLabel(raw: string): string {
  return raw
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export function chartColor(index: number): string {
  const palette = ['#2dd4bf', '#f59e0b', '#60a5fa', '#f87171', '#a78bfa', '#34d399'];
  return palette[index % palette.length];
}

export function statusColor(status: string): string {
  const normalized = status.trim().toLowerCase();
  if (normalized.includes('under')) {
    return '#f87171';
  }
  if (normalized.includes('over')) {
    return '#22c55e';
  }
  return '#f59e0b';
}
