import type { Config } from 'tailwindcss';

/**
 * Palette: a document-forensics desk.
 *  desk / sheet  : the surface a resume sits on, and the resume itself
 *  ink           : text and redaction bars
 *  gate          : TrustGate blue (actions, "protected")
 *  flag          : threat red
 *  marker        : highlighter yellow = "invisible to a human, visible to a parser"
 */
const config: Config = {
  // lib/ composes the layer demo classes (text-transparent among them); leaving it
  // out silently emptied the print layer.
  content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}', './lib/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        desk: '#EEF0F4',
        sheet: '#FFFFFF',
        ink: '#11131A',
        graphite: '#5B6070',
        rule: '#D9DCE4',
        marker: '#FFE55C',
        gate: { DEFAULT: '#2B3BFF', deep: '#1F2BD6', wash: '#E8EAFF' },
        flag: { DEFAULT: '#D42A1A', wash: '#FFE9E6' },
        safe: { DEFAULT: '#0B8A5F', wash: '#DDF5EA' },
        caution: { DEFAULT: '#8F5206', wash: '#FFF0D6' },
      },
      fontFamily: {
        sans: ['var(--font-display)', 'system-ui', 'sans-serif'],
        mono: ['var(--font-mono)', 'ui-monospace', 'monospace'],
      },
      borderRadius: { panel: '20px' },
      boxShadow: {
        sheet: '0 1px 0 #D9DCE4, 0 28px 40px -28px rgba(17, 19, 26, 0.4)',
      },
    },
  },
  plugins: [],
};
export default config;
