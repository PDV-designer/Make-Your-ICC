// desktop/build.js must refuse to build when desktop/package.json disagrees
// with the version in the root package.json.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');

const desktopDir = path.join(__dirname, '..');
const desktopVersion = require('../package.json').version;

// build.js loads dotenv, which is a desktop dependency that may not be
// installed when the tests run, so a stub is put on NODE_PATH.
function stubModules() {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'build-version-stub-'));
    fs.mkdirSync(path.join(dir, 'dotenv'));
    fs.writeFileSync(path.join(dir, 'dotenv', 'index.js'), 'module.exports = { config() {} };');
    return dir;
}

function loadBuildConfig(rootVersion) {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), 'build-version-root-'));
    fs.writeFileSync(path.join(root, 'package.json'), JSON.stringify({ version: rootVersion }));
    return spawnSync(process.execPath, ['-e', "const c = require('./build.js'); console.log(c.appId)"], {
        cwd: desktopDir,
        encoding: 'utf-8',
        env: { ...process.env, NODE_PATH: stubModules(), MYICC_ROOT: root },
    });
}

test('build.js loads when the versions agree', () => {
    const result = loadBuildConfig(desktopVersion);
    assert.equal(result.status, 0, result.stderr);
    assert.equal(result.stdout.trim(), 'com.makeyouricc.app');
});

test('build.js throws when the versions disagree', () => {
    const result = loadBuildConfig('99.0.0');
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /desktop\/package\.json has version/);
});
