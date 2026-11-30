import colors from 'tailwindcss/colors'

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        // The neutrals every component already uses (`slate-*`) are remapped to
        // a graphite scale. Slate leans blue, which read as a generic admin
        // dashboard; a neutral charcoal suits a fire service and lets the red
        // and orange accents carry the identity. One mapping here re-tints the
        // whole UI without touching each component.
        slate: colors.zinc,
        // Accent for focus, highlights and the primary action's gradient.
        fire: colors.orange,
        // Full 50-900 scales. A partial palette is worse than none: Tailwind
        // silently generates nothing for a missing shade, so a class like
        // `ring-emergency-200` looks correct in the source and renders no ring
        // at all.
        emergency: {
          50: '#fef2f2',
          100: '#fee2e2',
          200: '#fecaca',
          300: '#fca5a5',
          400: '#f87171',
          500: '#ef4444',
          600: '#dc2626',
          700: '#b91c1c',
          800: '#991b1b',
          900: '#7f1d1d',
        },
        info: {
          50: '#eff6ff',
          100: '#dbeafe',
          200: '#bfdbfe',
          300: '#93c5fd',
          400: '#60a5fa',
          500: '#3b82f6',
          600: '#2563eb',
          700: '#1d4ed8',
          800: '#1e40af',
          900: '#1e3a8a',
        },
      },
      keyframes: {
        // Content that has just arrived rises a few pixels into place. The
        // distance is deliberately small: it should read as the answer settling,
        // not as the page rearranging itself.
        'rise-in': {
          from: { opacity: '0', transform: 'translateY(6px)' },
          to: { opacity: '1', transform: 'none' },
        },
        'fade-in': {
          from: { opacity: '0' },
          to: { opacity: '1' },
        },
        // Popovers grow from just under their trigger, which is where the eye
        // already is when one opens.
        'pop-in': {
          from: { opacity: '0', transform: 'scale(0.97) translateY(-2px)' },
          to: { opacity: '1', transform: 'none' },
        },
      },
      animation: {
        // A decelerating curve, so motion stops rather than halts. `both` keeps
        // the first frame applied before the animation starts, which is what
        // stops a flash of the finished state on slow mounts.
        'rise-in': 'rise-in 0.22s cubic-bezier(0.16, 1, 0.3, 1) both',
        'fade-in': 'fade-in 0.2s ease-out both',
        'pop-in': 'pop-in 0.14s cubic-bezier(0.16, 1, 0.3, 1) both',
      },
      fontFamily: {
        // The variable families are loaded in `main.jsx`. The stack behind each
        // one still matters: it is what renders during the swap, and if the
        // files ever fail to load the page degrades to a near neighbour rather
        // than to the browser default.
        sans: [
          'Inter Variable',
          'Inter',
          'system-ui',
          '-apple-system',
          'Segoe UI',
          'Roboto',
          'Helvetica Neue',
          'sans-serif',
        ],
        // Coordinates, station ids and clock readouts. A fixed advance width
        // is what stops a figure shifting sideways as it updates.
        mono: [
          'JetBrains Mono Variable',
          'JetBrains Mono',
          'SFMono-Regular',
          'Menlo',
          'Consolas',
          'Liberation Mono',
          'monospace',
        ],
      },
    },
  },
  plugins: [],
}
