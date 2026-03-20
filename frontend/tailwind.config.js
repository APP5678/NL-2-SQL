/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/**/*.{js,jsx,ts,tsx}",
    "./public/index.html"
  ],
  theme: {
    extend: {
      colors: {
        // These are the brand colors that will resemble your logo
        // I have set them to professional blue/emerald, but you can 
        // tweak these hex codes to match your logo precisely.
        brand: {
          primary: '#3B82F6',   // High-energy Blue
          secondary: '#10B981', // Success Emerald
          accent: '#8B5CF6',    // Logic Purple
        },
        // Custom blacks for depth
        black: {
          DEFAULT: '#000000',   // Pure Black
          soft: '#050505',      // Slightly lighter for contrast
          card: '#0A0A0A',      // Card/Sidebar backgrounds
        }
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
      }
    },
  },
  plugins: [],
}