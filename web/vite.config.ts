import {defineConfig, loadEnv} from 'vite';
export default defineConfig(({mode}) => {
  const env = loadEnv(mode, '.', 'ASRS_');
  return {
    build:{rollupOptions:{input:{m1:'index.html',s2:'s2.html'}}},
    server:{host:'127.0.0.1',proxy:{'/api':env.ASRS_BACKEND_URL??'http://127.0.0.1:8000'}},
  };
});
