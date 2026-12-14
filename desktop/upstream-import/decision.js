// Pure helpers for the one-time "import from ICC Plus 2 desktop" step.
// Nothing here touches Electron, so it can be unit tested with plain Node.
const fs = require('fs');
const path = require('path');

// Upstream's electron-builder productName, which Electron uses as the
// userData folder name under appData.
const UPSTREAM_PRODUCT_NAME = 'ICC Plus 2';
// Upstream's fixed local server port. Its IndexedDB data is stored under the
// http://localhost:42007 origin once upstream has moved off file://.
const UPSTREAM_PORT = 42007;

const SKIPPED_PROFILE_ENTRIES = new Set([
    'Cache',
    'Code Cache',
    'GPUCache',
    'DawnCache',
    'DawnGraphiteCache',
    'DawnWebGPUCache',
    'GrShaderCache',
    'ShaderCache',
    'Crashpad',
    'logs',
]);

function upstreamUserDataPath(appDataPath, env = process.env) {
    if (env.MYICC_UPSTREAM_USERDATA) return env.MYICC_UPSTREAM_USERDATA;
    return path.join(appDataPath, UPSTREAM_PRODUCT_NAME);
}

// Mirrors the origin choice in main.js createWindow(): upstream loads
// http://localhost:PORT only after its file:// to localhost migration has
// finished (flag set and the migration file removed), and file:// otherwise.
function upstreamOrigin({ config, migrationFilePending }) {
    if (config && config.idbMigratedToApp && !migrationFilePending) {
        return `http://localhost:${UPSTREAM_PORT}`;
    }
    return 'file';
}

function nonEmptyDir(dir) {
    try {
        return fs.readdirSync(dir).length > 0;
    } catch {
        return false;
    }
}

// True when a Chromium profile directory holds any IndexedDB data, in either
// the classic layout (IndexedDB/<origin>.indexeddb.leveldb) or the storage
// bucket layout (WebStorage/<bucket>/IndexedDB).
function hasIndexedDBData(profileDir) {
    if (nonEmptyDir(path.join(profileDir, 'IndexedDB'))) return true;
    let buckets;
    try {
        buckets = fs.readdirSync(path.join(profileDir, 'WebStorage'));
    } catch {
        return false;
    }
    return buckets.some((bucket) => fs.existsSync(path.join(profileDir, 'WebStorage', bucket, 'IndexedDB')));
}

// importState is the value stored under 'upstreamImport' in the fork's
// electron-store: undefined until the first run has made a decision.
function decideUpstreamImport({ importState, forkHasData, upstreamExists, upstreamHasData }) {
    if (importState) return { offer: false, reason: 'already-handled' };
    if (forkHasData) return { offer: false, reason: 'fork-has-data' };
    if (!upstreamExists) return { offer: false, reason: 'no-upstream' };
    if (!upstreamHasData) return { offer: false, reason: 'upstream-empty' };
    return { offer: true, reason: 'first-run' };
}

// Used as the filter when copying upstream's profile to a temporary folder.
// name is the top-level entry name inside the profile directory.
function shouldCopyProfileEntry(name) {
    if (name.startsWith('Singleton')) return false;
    return !SKIPPED_PROFILE_ENTRIES.has(name);
}

module.exports = {
    UPSTREAM_PRODUCT_NAME,
    UPSTREAM_PORT,
    upstreamUserDataPath,
    upstreamOrigin,
    hasIndexedDBData,
    decideUpstreamImport,
    shouldCopyProfileEntry,
};
