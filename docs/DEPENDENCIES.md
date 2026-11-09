# Dependency notices

Python exact resolution is in `uv.lock`; frontend exact resolution in `web/package-lock.json`. No third-party art, CAD or code examples were imported. Visual meshes and synthetic model are original.

Runtime: salabim 26.0.8 (MIT, installed package LICENSE); FastAPI 0.121.0 (MIT); Uvicorn 0.38.0 (BSD-3-Clause); Three.js 0.180.0 (MIT); @noble/hashes 2.0.1 (MIT, browser SHA-256 validation on direct HTTP). Build/test: Vite 7.3.7 (MIT), TypeScript 5.9.3 (Apache-2.0), Playwright 1.56.1 (Apache-2.0), pytest 8.4.2 (MIT), httpx 0.28.1 (BSD-3-Clause). Full upstream notices remain in installed distribution metadata and node_modules packages, including transitive dependency notices; do not remove them when redistributing dependencies.

Chromium is downloaded by Playwright for verification and is not vendored into this repository. Browser tests enable software WebGL on the headless execution host. These tests do not measure real robot or GPU performance.
