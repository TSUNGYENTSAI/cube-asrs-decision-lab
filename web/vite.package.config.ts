import { defineConfig } from "vite";
/** The replay page alone, reading exported files next to it instead of the API. */
export default defineConfig({
  base: "./",
  define: { "import.meta.env.VITE_TRACE_ROOT": JSON.stringify("../runs") },
  build: { rollupOptions: { input: "operations.html" } },
});
