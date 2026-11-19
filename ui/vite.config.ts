import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"
import { viteSingleFile } from "vite-plugin-singlefile"

// The MCP App must be ONE html file with everything inlined: the host iframe has a deny-by-default CSP.
// (build:web arrives in Phase 4 and will get its own config.)
export default defineConfig({
  plugins: [react(), viteSingleFile()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    rollupOptions: { input: "mcp-app.html" },
  },
})
