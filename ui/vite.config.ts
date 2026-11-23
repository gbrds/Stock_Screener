import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"
import { viteSingleFile } from "vite-plugin-singlefile"

export default defineConfig(({ mode }) => {
  // `vite build --mode web`: the dashboard. Flask serves dist/web/ at "/" and its assets at "/assets/";
  // base "./" keeps the same build working at "/" and at the temporary "/next".
  if (mode === "web") {
    return {
      base: "./",
      plugins: [react()],
      build: { outDir: "dist/web", emptyOutDir: true, rollupOptions: { input: "index.html" } },
    }
  }
  // Default: the MCP App. It must be ONE html file with everything inlined: the host iframe has a
  // deny-by-default CSP. emptyOutDir stays off so this build does not delete dist/web.
  return {
    plugins: [react(), viteSingleFile()],
    build: { outDir: "dist", emptyOutDir: false, rollupOptions: { input: "mcp-app.html" } },
  }
})
