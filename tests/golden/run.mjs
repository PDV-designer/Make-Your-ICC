// Golden behavior-capture suite for the selection engine in src/lib/store/store.svelte.ts.
//
// Run from the repository root, after `npm install` in ICCPlus/ and ICCPlus_Viewer/:
//   node tests/golden/run.mjs                   check both stores against the goldens
//   node tests/golden/run.mjs --store creator   check one store (creator or viewer)
//   node tests/golden/run.mjs --update          capture new goldens from the creator store, then
//                                               check the viewer store against them
//   node tests/golden/run.mjs --only fixture-multi   limit to fixtures whose name contains the text
//
// For every project in tests/golden/fixtures/ the suite runs SEQUENCES action sequences of STEPS
// actions each. An action clicks a choice or selectable addon (select or deselect, decided by its
// current state, as the viewer's click handler does) or presses the plus or minus button of a
// multi-select choice. After each action it records the point total of every point type, and for
// every choice and selectable addon whether it is selected, its multi-select count, whether it is
// enabled and whether it is visible, plus the whole activated map.
//
// The sequences are generated once, with --update, from a seeded random generator that picks among
// the actions the viewer offers in the current state. The goldens in tests/golden/expected/ store the
// actions with the states, so a check replays the recorded actions and does not depend on the
// generator. Math.random is seeded the same way before every sequence.
//
// The check exits with code 1 if any state differs from the golden, and prints the first difference
// in each failing sequence.
import fs from 'node:fs';
import path from 'node:path';
import {
    openStore, fixturesDir, expectedDir, mulberry32, seedMathRandom, hashString,
    diffState, applyDiff, describeDifferences, formatAction, serializeGolden,
} from './lib.mjs';

const SEQUENCES = 16;
const STEPS = 40;
const FORMAT = 1;
// At most this many failing sequences are printed in detail, and at most two per fixture.
const MAX_REPORTED = 8;
const MAX_PER_FIXTURE = 2;

const args = process.argv.slice(2);
const update = args.includes('--update');
const storeArg = args.includes('--store') ? args[args.indexOf('--store') + 1] : null;
const only = args.includes('--only') ? args[args.indexOf('--only') + 1] : null;

const started = Date.now();
const fixtures = fs.readdirSync(fixturesDir).filter(f => f.endsWith('.json') && (!only || f.includes(only))).sort();
const goldenPath = (fixture) => path.join(expectedDir, fixture);

function pick(rng, candidates) {
    const total = candidates.reduce((s, c) => s + c.w, 0);
    let r = rng() * total;
    for (const c of candidates) {
        r -= c.w;
        if (r < 0) return c.a;
    }
    return candidates[candidates.length - 1].a;
}

// Some actions make the upstream store throw (for example, deselecting a choice that divides a point
// type after a choice that multiplies two point types). In the viewer the click handler's promise is
// rejected and the state stays as the store left it. The suite does the same: it records the error
// message with the step, keeps going from the state the store left, and checks the message on replay.
async function applyCatching(engine, a) {
    try {
        await engine.apply(a);
        return null;
    } catch (err) {
        return String(err?.message ?? err);
    }
}

async function capture(engine, fixture) {
    const text = fs.readFileSync(path.join(fixturesDir, fixture), 'utf8');
    const golden = { fixture, format: FORMAT, initial: null, sequences: [] };
    for (let i = 0; i < SEQUENCES; i++) {
        const seed = (hashString(fixture) + i) >>> 0;
        seedMathRandom(seed);
        await engine.load(text);
        let prev = engine.snapshot();
        if (i === 0) golden.initial = prev;
        const rng = mulberry32(seed);
        const steps = [];
        for (let j = 0; j < STEPS; j++) {
            const candidates = engine.candidates();
            if (candidates.length === 0) break;
            const a = pick(rng, candidates);
            const e = await applyCatching(engine, a);
            const next = engine.snapshot();
            steps.push(e ? { a, d: diffState(prev, next), e } : { a, d: diffState(prev, next) });
            prev = next;
        }
        golden.sequences.push({ seed, steps });
    }
    return golden;
}

// Replays every sequence of one golden and returns a list of failures, one per failing sequence.
async function check(engine, fixture, golden) {
    const text = fs.readFileSync(path.join(fixturesDir, fixture), 'utf8');
    const failures = [];
    for (let i = 0; i < golden.sequences.length; i++) {
        const seq = golden.sequences[i];
        seedMathRandom(seq.seed);
        await engine.load(text);
        let expected = golden.initial;
        let actual = engine.snapshot();
        let diff = describeDifferences(expected, actual);
        if (diff.length > 0) {
            failures.push({ sequence: i, step: -1, actions: [], diff });
            continue;
        }
        for (let j = 0; j < seq.steps.length; j++) {
            const { a, d, e } = seq.steps[j];
            const error = await applyCatching(engine, a);
            expected = applyDiff(expected, d);
            actual = engine.snapshot();
            diff = describeDifferences(expected, actual);
            if ((e ?? null) !== error) diff.unshift(`store error: expected ${JSON.stringify(e ?? null)}, got ${JSON.stringify(error)}`);
            if (diff.length > 0) {
                failures.push({ sequence: i, step: j, actions: seq.steps.slice(0, j + 1).map(s => formatAction(s.a)), diff });
                break;
            }
        }
    }
    return failures;
}

function report(storeName, fixture, failures, budget) {
    let printed = 0;
    for (const f of failures) {
        if (printed >= budget) break;
        printed += 1;
        if (f.step < 0) {
            console.log(`  ${storeName} ${fixture} sequence ${f.sequence}: the state right after loading differs`);
        } else {
            console.log(`  ${storeName} ${fixture} sequence ${f.sequence}, step ${f.step + 1} (${f.actions[f.actions.length - 1]}):`);
            const shown = f.actions.length > 12 ? ['...', ...f.actions.slice(-12)] : f.actions;
            console.log(`    actions: ${shown.join(', ')}`);
        }
        for (const line of f.diff) console.log(`    ${line}`);
    }
    return printed;
}

const storeNames = update ? ['creator', 'viewer'] : storeArg ? [storeArg] : ['creator', 'viewer'];
let failedSequences = 0;
let reported = 0;
let missing = [];

if (update) fs.mkdirSync(expectedDir, { recursive: true });

for (const storeName of storeNames) {
    const engine = await openStore(storeName);
    try {
        for (const fixture of fixtures) {
            if (update && storeName === 'creator') {
                const golden = await capture(engine, fixture);
                fs.writeFileSync(goldenPath(fixture), serializeGolden(golden));
                const steps = golden.sequences.reduce((s, q) => s + q.steps.length, 0);
                console.log(`captured ${fixture}: ${golden.sequences.length} sequences, ${steps} steps`);
            }
            if (!fs.existsSync(goldenPath(fixture))) {
                missing.push(fixture);
                continue;
            }
            const golden = JSON.parse(fs.readFileSync(goldenPath(fixture), 'utf8'));
            const failures = await check(engine, fixture, golden);
            failedSequences += failures.length;
            const steps = golden.sequences.reduce((s, q) => s + q.steps.length, 0);
            console.log(`${failures.length === 0 ? 'PASS' : 'FAIL'}  ${storeName.padEnd(7)} ${fixture}: ${golden.sequences.length} sequences, ${steps} steps${failures.length ? `, ${failures.length} sequence(s) differ` : ''}`);
            if (failures.length > 0 && reported < MAX_REPORTED) reported += report(storeName, fixture, failures, Math.min(MAX_PER_FIXTURE, MAX_REPORTED - reported));
        }
    } finally {
        await engine.close();
    }
}

missing = [...new Set(missing)];
for (const fixture of missing) console.log(`FAIL  ${fixture} has no golden in tests/golden/expected/. Run with --update to capture one.`);
const goldens = fs.existsSync(expectedDir) ? fs.readdirSync(expectedDir).filter(f => f.endsWith('.json')) : [];
const orphans = only ? [] : goldens.filter(g => !fixtures.includes(g));
for (const g of orphans) console.log(`FAIL  tests/golden/expected/${g} has no fixture with the same name.`);

const seconds = ((Date.now() - started) / 1000).toFixed(1);
const ok = failedSequences === 0 && missing.length === 0 && orphans.length === 0;
console.log(ok
    ? `\nAll goldens matched (${storeNames.join(' and ')} store, ${fixtures.length} fixtures) in ${seconds} s.`
    : `\n${failedSequences} sequence(s) differ from the goldens, ${missing.length} fixture(s) without a golden, ${orphans.length} golden(s) without a fixture. ${seconds} s.`);
process.exit(ok ? 0 : 1);
