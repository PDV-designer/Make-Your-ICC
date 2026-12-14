import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import { fileURLToPath, URL } from 'node:url'
import { readFileSync } from 'node:fs'

// The version lives in the root package.json and is injected as __APP_VERSION__.
const appVersion: string = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf-8')).version
if (!/^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$/.test(appVersion)) {
  throw new Error(`Root package.json version "${appVersion}" is not a valid X.Y.Z version.`)
}

// https://vite.dev/config/
export default defineConfig({
  define: {
    __APP_VERSION__: JSON.stringify(appVersion),
  },
  plugins: [svelte()],
  resolve: {
    alias: {
      $lib: fileURLToPath(new URL('./src/lib', import.meta.url))
    }
  },
  base: './',
  build: {
    assetsDir: 'assets',
    outDir: 'dist/desktop',
    cssCodeSplit: true,
    rolldownOptions: {
      input: 'index.html',
      output: {
        entryFileNames: 'js/app.d3103a3b.js',
        chunkFileNames: 'js/[name].ae283b72.js',
        codeSplitting: {
          groups: [
            {
              name: 'chunk-vendors',
              test: /node_modules/,
              priority: 10,
            }
          ],
        },
        assetFileNames: (assetInfo) => {
          const name = assetInfo.names ? assetInfo.names[0] : undefined;
          if (name && name.endsWith('.css')) {
            if (name.includes('vendor') || name.includes('node_modules')) {
              return 'css/chunk-vendors.ebaa52b5[extname]';
            }
            return 'css/app.e7eb167a[extname]';
          }
          return 'assets/[name][extname]';
        },
      }
    },
    minify: 'terser',
    terserOptions: {
      mangle:{
        reserved: ['app'],
      }
    }
  }
})
