import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 60000,
  use: {
    baseURL: "http://127.0.0.1:5176",
    viewport: { width: 1440, height: 1080 },
    launchOptions: {
      args: [
        "--no-sandbox",
        "--use-gl=angle",
        "--use-angle=swiftshader",
        "--enable-unsafe-swiftshader",
      ],
    },
  },
  webServer: [
    {
      command:
        "../.venv/bin/uvicorn asrs.interfaces.api:app --host 127.0.0.1 --port 8016",
      url: "http://127.0.0.1:8016/api/fixture",
      reuseExistingServer: false,
    },
    {
      command: "npm run dev -- --port 5176 --strictPort",
      env: { ASRS_BACKEND_URL: "http://127.0.0.1:8016" },
      url: "http://127.0.0.1:5176",
      reuseExistingServer: false,
    },
  ],
  reporter: [["list"], ["json", { outputFile: "test-results/results.json" }]],
});
