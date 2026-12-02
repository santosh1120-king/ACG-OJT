/** @type {import('tailwindcss').Config} */
// Tell Tailwind where to look for class names, and map the design tokens (CSS variables in
// src/index.css) to semantic color names so light and dark mode switch from one place.
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: ['class', '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        canvas: token('canvas'),
        surface: token('surface'),
        sunken: token('sunken'),
        line: token('line'),
        'line-strong': token('line-strong'),
        ink: token('ink'),
        'ink-2': token('ink-2'),
        'ink-3': token('ink-3'),
        brand: token('brand'),
        'brand-strong': token('brand-strong'),
        'brand-soft': token('brand-soft'),
        'brand-ink': token('brand-ink'),
        'on-brand': token('on-brand'),
        nav: token('nav'),
        'nav-ink': token('nav-ink'),
        'nav-muted': token('nav-muted'),
        ok: token('ok'),
        'ok-soft': token('ok-soft'),
        warn: token('warn'),
        'warn-soft': token('warn-soft'),
        bad: token('bad'),
        'bad-soft': token('bad-soft'),
        info: token('info'),
        'info-soft': token('info-soft'),
        code: token('code'),
        'code-ink': token('code-ink'),
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', 'sans-serif'],
        mono: ['"JetBrains Mono"', '"Cascadia Code"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      // One typographic scale: page title, section title, card title, body, secondary, metadata, label.
      fontSize: {
        'page-title': ['1.5rem', { lineHeight: '2rem', fontWeight: '650', letterSpacing: '-0.015em' }],
        'section-title': ['1.0625rem', { lineHeight: '1.5rem', fontWeight: '600', letterSpacing: '-0.01em' }],
        'card-title': ['0.9375rem', { lineHeight: '1.375rem', fontWeight: '600' }],
        body: ['0.875rem', { lineHeight: '1.375rem' }],
        secondary: ['0.8125rem', { lineHeight: '1.25rem' }],
        meta: ['0.75rem', { lineHeight: '1rem' }],
        label: ['0.6875rem', { lineHeight: '1rem', fontWeight: '600', letterSpacing: '0.06em' }],
        code: ['0.8125rem', { lineHeight: '1.25rem' }],
      },
      borderRadius: { card: '0.75rem', control: '0.5rem' },
      boxShadow: {
        card: '0 1px 2px rgb(var(--shadow) / 0.06), 0 1px 1px rgb(var(--shadow) / 0.04)',
        pop: '0 12px 32px -8px rgb(var(--shadow) / 0.28), 0 4px 10px -4px rgb(var(--shadow) / 0.12)',
      },
      spacing: { sidebar: '15rem', 'sidebar-collapsed': '4.25rem', header: '3.75rem' },
      keyframes: {
        'fade-in': { from: { opacity: '0', transform: 'translateY(4px)' }, to: { opacity: '1', transform: 'none' } },
        'pulse-soft': { '0%,100%': { opacity: '1' }, '50%': { opacity: '0.45' } },
      },
      animation: { 'fade-in': 'fade-in 160ms ease-out both', 'pulse-soft': 'pulse-soft 1.6s ease-in-out infinite' },
    },
  },
  plugins: [],
};
