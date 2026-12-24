import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig(({ mode }) => ({
  plugins: [
    react(),
    tailwindcss(),
    {
      name: "companion-entry",
      transformIndexHtml: {
        order: "pre",
        handler(html) {
          return mode === "companion"
            ? html
                .replace("/src/main.tsx", "/src/Companion.tsx")
                .replace(
                  "Inspect and download media to this computer.",
                  "Prepare links in your browser and open the local Windows downloader.",
                )
            : html;
        },
      },
    },
  ],
  build: { outDir: mode === "companion" ? "web-dist" : "dist" },
}));
