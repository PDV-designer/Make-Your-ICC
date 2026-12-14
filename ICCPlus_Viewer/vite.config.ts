import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import { fileURLToPath, URL } from 'node:url'
import { readFileSync } from 'node:fs'
import legacy from '@vitejs/plugin-legacy'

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
  plugins: [
    svelte(),
    legacy({
      targets: [
        'chrome >= 49',
        'firefox >= 45',
        'safari >= 10',
        'ios_saf >= 10',
        'edge >= 15',
        'android >= 7',
      ],
      additionalLegacyPolyfills: [
        'core-js/features/dom-collections',
        'whatwg-fetch',
        'abortcontroller-polyfill/dist/polyfill-patch-fetch',
      ],
    }),
  ],
  resolve: {
    alias: {
      $lib: fileURLToPath(new URL('./src/lib', import.meta.url))
    }
  },
  base: './',
  build: {
    assetsDir: 'assets',
    cssCodeSplit: true,
    manifest: true,
    rolldownOptions: {
      input: fileURLToPath(new URL('./index.html', import.meta.url)),
      output: {
        entryFileNames: 'js/app.[hash].js',
        chunkFileNames: 'js/[name].[hash].js',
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
              return 'css/chunk-vendors.[hash][extname]';
            }
            return 'css/app.[hash][extname]';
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
