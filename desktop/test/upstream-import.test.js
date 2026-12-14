const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const {
    UPSTREAM_PRODUCT_NAME,
    UPSTREAM_PORT,
    upstreamUserDataPath,
    upstreamOrigin,
    hasIndexedDBData,
    decideUpstreamImport,
    shouldCopyProfileEntry,
} = require('../upstream-import/decision');

function tempDir() {
    return fs.mkdtempSync(path.join(os.tmpdir(), 'upstream-import-test-'));
}

test('upstream userData is the ICC Plus 2 folder under appData', () => {
    assert.equal(UPSTREAM_PRODUCT_NAME, 'ICC Plus 2');
    assert.equal(upstreamUserDataPath('/home/u/.config', {}), path.join('/home/u/.config', 'ICC Plus 2'));
});

test('an environment override replaces the upstream userData path', () => {
    assert.equal(upstreamUserDataPath('/home/u/.config', { MYICC_UPSTREAM_USERDATA: '/tmp/other' }), '/tmp/other');
});

test('upstream data is on the localhost origin once upstream finished its own migration', () => {
    assert.equal(UPSTREAM_PORT, 42007);
    assert.equal(upstreamOrigin({ config: { idbMigratedToApp: true }, migrationFilePending: false }), 'http://localhost:42007');
});

test('upstream data is on the file origin when upstream never migrated or is mid-migration', () => {
    assert.equal(upstreamOrigin({ config: {}, migrationFilePending: false }), 'file');
    assert.equal(upstreamOrigin({ config: null, migrationFilePending: false }), 'file');
    assert.equal(upstreamOrigin({ config: { idbMigratedToApp: true }, migrationFilePending: true }), 'file');
});

test('hasIndexedDBData is false for a missing or empty profile', () => {
    const dir = tempDir();
    assert.equal(hasIndexedDBData(path.join(dir, 'missing')), false);
    assert.equal(hasIndexedDBData(dir), false);
    fs.mkdirSync(path.join(dir, 'IndexedDB'));
    assert.equal(hasIndexedDBData(dir), false);
});

test('hasIndexedDBData finds the classic IndexedDB layout', () => {
    const dir = tempDir();
    fs.mkdirSync(path.join(dir, 'IndexedDB', 'file__0.indexeddb.leveldb'), { recursive: true });
    assert.equal(hasIndexedDBData(dir), true);
});

test('hasIndexedDBData finds the storage-bucket layout', () => {
    const dir = tempDir();
    fs.mkdirSync(path.join(dir, 'WebStorage', '1', 'IndexedDB'), { recursive: true });
    assert.equal(hasIndexedDBData(dir), true);
});

const firstRunWithUpstream = {
    importState: undefined,
    forkHasData: false,
    upstreamExists: true,
    upstreamHasData: true,
};

test('the import is offered on first run when the fork is empty and upstream has data', () => {
    assert.deepEqual(decideUpstreamImport(firstRunWithUpstream), { offer: true, reason: 'first-run' });
});

test('the import is not offered again once it was handled', () => {
    for (const importState of ['imported', 'declined', 'not-needed']) {
        const decision = decideUpstreamImport({ ...firstRunWithUpstream, importState });
        assert.equal(decision.offer, false, importState);
        assert.equal(decision.reason, 'already-handled');
    }
});

test('the import is not offered when the fork already has data', () => {
    assert.deepEqual(decideUpstreamImport({ ...firstRunWithUpstream, forkHasData: true }), { offer: false, reason: 'fork-has-data' });
});

test('the import is not offered when there is no upstream install or it has no data', () => {
    assert.deepEqual(decideUpstreamImport({ ...firstRunWithUpstream, upstreamExists: false, upstreamHasData: false }), { offer: false, reason: 'no-upstream' });
    assert.deepEqual(decideUpstreamImport({ ...firstRunWithUpstream, upstreamHasData: false }), { offer: false, reason: 'upstream-empty' });
});

test('profile copy skips caches, logs and singleton locks', () => {
    for (const name of ['Cache', 'Code Cache', 'GPUCache', 'DawnGraphiteCache', 'DawnWebGPUCache', 'Crashpad', 'logs', 'SingletonLock', 'SingletonSocket', 'SingletonCookie']) {
        assert.equal(shouldCopyProfileEntry(name), false, name);
    }
    for (const name of ['IndexedDB', 'WebStorage', 'Local Storage', 'Session Storage', 'config.json', 'Preferences']) {
        assert.equal(shouldCopyProfileEntry(name), true, name);
    }
});
