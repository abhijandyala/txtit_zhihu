/** @type {import('tailwindcss').Config} */
module.exports = {
    // `overline` is a Tailwind utility; without this an app's own eyebrow-label class draws a line above the text.
    blocklist: ["overline"],
    darkMode: ["class"],
    content: [
    "./src/**/*.{js,jsx,ts,tsx}",
    "./public/index.html"
  ],
  theme: {
    extend: {
      borderRadius: {
        panel: '12px',
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 2px)',
        sm: 'calc(var(--radius) - 4px)'
      },
      colors: {
        // App-wide remap (Booked's look): the old bluish greys become Booked's neutral ink greys, and the old teal
        // accent becomes Txtit's vermilion. Pages then use the accent sparingly.
        slate: { 50: '#F8F8F8', 100: '#F1F4F4', 200: '#E6E8EB', 300: '#D3D7DC', 400: '#A8A8AE', 500: '#636D7A',
                 600: '#505761', 700: '#3A3F46', 800: '#34373C', 900: '#27292D', 950: '#1E1F22' },
        teal: { 50: '#FEF4F0', 100: '#FDE6DD', 200: '#FAC9B7', 300: '#F6A488', 400: '#F47B58', 500: '#F2542D',
                600: '#DB4522', 700: '#C93F1C', 800: '#A13318', 900: '#7A2814', 950: '#43140A' },
        // Landing design system (from Booked's site) + Txtit's accent: vermilion, the seal-stamp red (印章红)
        // charcoal instead of black; fog/mist instead of plain white for large areas
        ink: '#27292D',
        night: '#1E1F22',
        fog: '#EDEFF2',
        mist: '#F5F6F8',
        hairline: '#E6E8EB',
        body: '#505761',
        canvas: '#F1F4F4',
        paper: '#F8F8F8',
        fill: 'rgba(168,168,174,0.1)',
        seal: { DEFAULT: '#D4401D', soft: '#FBE7E1', deep: '#B23517' }, // #D4401D: white text 4.6:1 (WCAG AA)
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        card: {
          DEFAULT: 'hsl(var(--card))',
          foreground: 'hsl(var(--card-foreground))'
        },
        popover: {
          DEFAULT: 'hsl(var(--popover))',
          foreground: 'hsl(var(--popover-foreground))'
        },
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))'
        },
        secondary: {
          DEFAULT: 'hsl(var(--secondary))',
          foreground: 'hsl(var(--secondary-foreground))'
        },
        muted: {
          DEFAULT: 'hsl(var(--muted))',
          foreground: 'hsl(var(--muted-foreground))'
        },
        accent: {
          DEFAULT: 'hsl(var(--accent))',
          foreground: 'hsl(var(--accent-foreground))'
        },
        destructive: {
          DEFAULT: 'hsl(var(--destructive))',
          foreground: 'hsl(var(--destructive-foreground))'
        },
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
        chart: {
          '1': 'hsl(var(--chart-1))',
          '2': 'hsl(var(--chart-2))',
          '3': 'hsl(var(--chart-3))',
          '4': 'hsl(var(--chart-4))',
          '5': 'hsl(var(--chart-5))'
        }
      },
      keyframes: {
        'accordion-down': {
          from: {
            height: '0'
          },
          to: {
            height: 'var(--radix-accordion-content-height)'
          }
        },
        'accordion-up': {
          from: {
            height: 'var(--radix-accordion-content-height)'
          },
          to: {
            height: '0'
          }
        }
      },
      animation: {
        'accordion-down': 'accordion-down 0.2s ease-out',
        'accordion-up': 'accordion-up 0.2s ease-out'
      }
    }
  },
  plugins: [require("tailwindcss-animate")],
};
