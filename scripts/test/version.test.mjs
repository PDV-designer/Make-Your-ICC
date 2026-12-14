import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import {
    tagToVersion,
    checkTag,
    checkPackageVersions,
    readVersion,
    isValidVersion,
} from '../lib/version.cjs';

const scriptsDir = path.dirname(path.dirname(fileURLToPath(import.meta.url)));

test('isValidVersion accepts X.Y.Z and prerelease suffixes', () => {
    assert.equal(isValidVersion('2.11.4'), true);
    assert.equal(isValidVersion('3.0.0-beta.1'), true);
    assert.equal(isValidVersion('v2.11.4'), false);
    assert.equal(isValidVersion('2.11'), false);
    assert.equal(isValidVersion(undefined), false);
});

test('tagToVersion strips the v prefix and refs/tags/', () => {
    assert.equal(tagToVersion('v2.11.4'), '2.11.4');
    assert.equal(tagToVersion('refs/tags/v2.11.4'), '2.11.4');
    assert.equal(tagToVersion('v3.0.0-beta.1'), '3.0.0-beta.1');
});

test('tagToVersion returns null for tags that are not vX.Y.Z', () => {
    assert.equal(tagToVersion('2.11.4'), null);
    assert.equal(tagToVersion('release-1'), null);
    assert.equal(tagToVersion('v2.11'), null);
});

test('checkTag passes when the tag matches the version', () => {
    assert.deepEqual(checkTag('v2.11.4', '2.11.4'), { ok: true, message: 'Tag v2.11.4 matches version 2.11.4.' });
});

test('checkTag fails when the tag disagrees with the version', () => {
    const result = checkTag('v2.11.5', '2.11.4');
    assert.equal(result.ok, false);
    assert.match(result.message, /v2\.11\.5/);
    assert.match(result.message, /2\.11\.4/);
});

test('checkTag fails for a tag that is not vX.Y.Z', () => {
    const result = checkTag('nightly', '2.11.4');
    assert.equal(result.ok, false);
    assert.match(result.message, /not of the form vX\.Y\.Z/);
});

test('checkPackageVersions lists each package whose version differs', () => {
    const problems = checkPackageVersions('2.11.4', [
        { file: 'desktop/package.json', version: '2.11.4' },
        { file: 'other/package.json', version: '2.11.3' },
    ]);
    assert.equal(problems.length, 1);
    assert.match(problems[0], /other\/package\.json/);
    assert.match(problems[0], /2\.11\.3/);
});

test('readVersion reads and validates the version field', () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'version-test-'));
    const file = path.join(dir, 'package.json');
    fs.writeFileSync(file, JSON.stringify({ version: '1.2.3' }));
    assert.equal(readVersion(file), '1.2.3');
    fs.writeFileSync(file, JSON.stringify({ version: 'one' }));
    assert.throws(() => readVersion(file), /not a valid version/);
});

function makeRepo(rootVersion, desktopVersion) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'version-repo-'));
    fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({ version: rootVersion }));
    fs.mkdirSync(path.join(dir, 'desktop'));
    fs.writeFileSync(path.join(dir, 'desktop', 'package.json'), JSON.stringify({ version: desktopVersion }, null, '\t') + '\n');
    return dir;
}

function runScript(name, args, cwd, env = {}) {
    return spawnSync(process.execPath, [path.join(scriptsDir, name), ...args], {
        cwd,
        encoding: 'utf-8',
        env: { ...process.env, GITHUB_REF: '', GITHUB_REF_TYPE: '', GITHUB_REF_NAME: '', MYICC_ROOT: cwd, ...env },
    });
}

test('check-version exits 0 when the tag and desktop version agree', () => {
    const dir = makeRepo('2.11.4', '2.11.4');
    const result = runScript('check-version.mjs', ['v2.11.4'], dir);
    assert.equal(result.status, 0, result.stderr);
});

test('check-version exits 1 when the tag disagrees', () => {
    const dir = makeRepo('2.11.4', '2.11.4');
    const result = runScript('check-version.mjs', ['v2.12.0'], dir);
    assert.equal(result.status, 1);
    assert.match(result.stderr, /v2\.12\.0/);
});

test('check-version reads the tag from GITHUB_REF on a tag build', () => {
    const dir = makeRepo('2.11.4', '2.11.4');
    const result = runScript('check-version.mjs', [], dir, { GITHUB_REF: 'refs/tags/v9.9.9' });
    assert.equal(result.status, 1);
    assert.match(result.stderr, /v9\.9\.9/);
});

test('check-version exits 1 when desktop/package.json disagrees', () => {
    const dir = makeRepo('2.11.4', '2.11.3');
    const result = runScript('check-version.mjs', [], dir);
    assert.equal(result.status, 1);
    assert.match(result.stderr, /desktop\/package\.json/);
});

test('sync-version writes the root version into desktop/package.json', () => {
    const dir = makeRepo('2.12.0', '2.11.4');
    const result = runScript('sync-version.mjs', [], dir);
    assert.equal(result.status, 0, result.stderr);
    const desktop = fs.readFileSync(path.join(dir, 'desktop', 'package.json'), 'utf-8');
    assert.equal(JSON.parse(desktop).version, '2.12.0');
    assert.match(desktop, /\n\t"version"/, 'keeps tab indentation');
    assert.equal(runScript('check-version.mjs', [], dir).status, 0);
});
