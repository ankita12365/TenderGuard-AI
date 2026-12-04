import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    host: "0.0.0.0",
    port: 3000,
    proxy: {
      // In Docker Compose the backend service is reachable at http://backend:8000
      // When running locally outside Docker, it's http://localhost:8000
      "/api": {
        target: process.env.BACKEND_URL ?? "http://backend:8000",
        changeOrigin: true,
      },
    },
  },
});
