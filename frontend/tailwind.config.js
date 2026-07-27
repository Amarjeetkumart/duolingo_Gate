/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#0f172a',
        paper: '#f8fafc',
        moss: '#16a34a',
        sun: '#f59e0b',
        ocean: '#0ea5e9',
        rose: '#f43f5e',
      },
      boxShadow: {
        glow: '0 20px 60px rgba(22, 163, 74, 0.22)',
      },
      backgroundImage: {
        'radial-glow': 'radial-gradient(circle at top, rgba(34,197,94,0.18), transparent 40%), radial-gradient(circle at bottom right, rgba(14,165,233,0.16), transparent 35%)',
      },
    },
  },
  plugins: [],
}
