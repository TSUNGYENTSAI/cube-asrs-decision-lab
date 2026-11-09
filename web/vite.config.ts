import {defineConfig, loadEnv} from 'vite';
export default defineConfig(({mode}) => {
  const env = loadEnv(mode, '.', 'ASRS_');
  return {
    build:{rollupOptions:{input:{lab:'index.html',m1:'m1.html',s2:'s2.html'}}},
    server:{host:'0.0.0.0',proxy:{'/api':env.ASRS_BACKEND_URL??'http://127.0.0.1:8000'}},
  };
});
