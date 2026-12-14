import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { findViolations, RULES, ALLOWED } from '../check-branding.mjs';

const scriptsDir = path.dirname(path.dirname(fileURLToPath(import.meta.url)));

test('flags each kind of upstream branding', () => {
    const files = [
        { path: 'src/a.svelte', text: 'see https://github.com/wahaha303/ICCPlus' },
        { path: 'src/b.ts', text: 'https://hikawasisters.neocities.org/ICCPlus2/' },
        { path: 'src/c.svelte', text: '<a href="https://ko-fi.com/someone">' },
        { path: 'index.html', text: '<title>ICC Plus 2</title>' },
        { path: 'viewer/index.html', text: '<title>CYOA Plus 2</title>' },
        { path: 'desktop/build.js', text: "appId: 'com.iccplus.app'" },
        { path: 'src/About.svelte', text: '<b>Interactive CYOA Creator Plus</b>' },
    ];
    const rules = findViolations(files, RULES, []).map((v) => v.rule).sort();
    assert.deepEqual(rules, ['creator-plus', 'cyoa-plus', 'hikawasisters', 'icc-plus-desktop', 'icc-plus-name', 'ko-fi', 'wahaha303'].sort());
});

test('reports the file and line number of each match', () => {
    const violations = findViolations([{ path: 'x.js', text: 'ok\nok\n// wahaha303\n' }], RULES, []);
    assert.equal(violations.length, 1);
    assert.equal(violations[0].file, 'x.js');
    assert.equal(violations[0].line, 3);
});

test('the credit line with a capitalized Wahaha303 is not flagged', () => {
    const text = 'Maintained by PDV; forked from ICCPv2 by Wahaha303';
    assert.deepEqual(findViolations([{ path: 'src/App.svelte', text }], RULES, []), []);
});

test('internal ICCPlus identifiers are not flagged', () => {
    const text = "indexedDB.open('ICCPlus', 1);\nname: 'ICCPlus',";
    assert.deepEqual(findViolations([{ path: 'src/editor.ts', text }], RULES, []), []);
});

test('allowlist entries suppress only the named rules in the named files', () => {
    const allowed = [{ path: /^LICENSE$/, rules: ['wahaha303'] }];
    const files = [
        { path: 'LICENSE', text: 'Copyright (c) 2024-2025 wahaha303' },
        { path: 'LICENSE', text: 'see https://hikawasisters.neocities.org' },
        { path: 'other/LICENSE', text: 'Copyright (c) 2024-2025 wahaha303' },
    ];
    const violations = findViolations(files, RULES, allowed);
    assert.deepEqual(violations.map((v) => `${v.file}:${v.rule}`), ['LICENSE:hikawasisters', 'other/LICENSE:wahaha303']);
});

test('allowlist entries with a line pattern only cover matching lines', () => {
    const allowed = [{ path: /^a\.js$/, rules: ['icc-plus-name'], line: /UPSTREAM/ }];
    const files = [{ path: 'a.js', text: "const UPSTREAM = 'ICC Plus 2';\nconst title = 'ICC Plus 2';" }];
    const violations = findViolations(files, RULES, allowed);
    assert.equal(violations.length, 1);
    assert.equal(violations[0].line, 2);
});

test('every allowlist entry gives a reason', () => {
    for (const entry of ALLOWED) assert.ok(entry.reason, `missing reason for ${entry.path}`);
});

test('the repository has no leftover upstream branding', () => {
    const result = spawnSync(process.execPath, [path.join(scriptsDir, 'check-branding.mjs')], { encoding: 'utf-8' });
    assert.equal(result.status, 0, result.stdout + result.stderr);
});
