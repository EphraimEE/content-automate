/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        youtube: {
          DEFAULT: '#FF0000',
          dark: '#CC0000',
        },
        tiktok: {
          DEFAULT: '#00F2EA',
          dark: '#00D2C8',
        },
        twitter: {
          DEFAULT: '#1DA1F2',
          dark: '#1A91DA',
        }
      }
    },
  },
  plugins: [],
}
