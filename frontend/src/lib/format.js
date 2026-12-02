// Small, pure helpers for showing times, sizes and text.

/** "just now", "5 min ago", "3 h ago", "2 d ago", or a date for anything older than a month. */
export function timeAgo(value, now = Date.now()) {
  if (!value) return '';
  const time = new Date(value).getTime();
  if (Number.isNaN(time)) return '';
  const seconds = Math.max(0, Math.round((now - time) / 1000));
  if (seconds < 45) return 'just now';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days} d ago`;
  return new Date(time).toLocaleDateString();
}

/** A full local date and time for tooltips and audit views. */
export function formatDateTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleString();
}

/** Greeting that follows the viewer's local hour instead of always saying "morning". */
export function greeting(hour = new Date().getHours()) {
  if (hour < 5) return 'Working late';
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
}

export function formatBytes(bytes) {
  if (bytes == null) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function formatDuration(ms) {
  if (ms == null) return '';
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(ms < 10000 ? 1 : 0)} s`;
}

/** Turn requirement text (often Markdown) into a one-line title: markers such as "#" and "-" are dropped. */
export function plainTitle(text, length = 90) {
  const clean = (text || '').replace(/^[#>*\-\s]+/gm, '').replace(/\s+/g, ' ').trim();
  return truncate(clean, length);
}

export function truncate(text, length = 120) {
  const value = text || '';
  return value.length > length ? `${value.slice(0, length - 1)}…` : value;
}

/** Pull a readable message out of an axios error or any thrown value. */
export function errorMessage(error, fallback = 'Something went wrong. Please try again.') {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length) return detail.map((item) => item.msg).filter(Boolean).join('; ') || fallback;
  if (error?.code === 'ERR_NETWORK' || (error?.request && !error?.response)) return 'Cannot reach the server. Check that the backend is running.';
  return fallback;
}
