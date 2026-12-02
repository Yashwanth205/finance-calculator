export function fmtCurrency(value, showSign = false) {
  const num = Number(value) || 0;
  const formatted = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(Math.abs(num));
  if (num < 0) return `-${formatted}`;
  if (showSign && num > 0) return `+${formatted}`;
  return formatted;
}

export function fmtCurrencyExact(value, showSign = false) {
  const num = Number(value) || 0;
  const formatted = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(num));
  if (num < 0) return `-${formatted}`;
  if (showSign && num > 0) return `+${formatted}`;
  return formatted;
}

export function fmtPct(value, showSign = false) {
  const num = Number(value) || 0;
  const abs = Math.abs(num).toFixed(2);
  if (num < 0) return `-${abs}%`;
  if (showSign && num > 0) return `+${abs}%`;
  return `${abs}%`;
}

export function fmtPp(value) {
  const num = Number(value) || 0;
  const abs = Math.abs(num).toFixed(2);
  if (num < 0) return `-${abs} pp`;
  if (num > 0) return `+${abs} pp`;
  return `0.00 pp`;
}
