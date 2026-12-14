// Shared code for the golden behavior-capture suite.
//
// openStore() loads one package's src/lib/store/store.svelte.ts through Vite's SSR loader, with the
// browser globals the store reads stubbed out. The returned object can load a project, apply one
// action the way the viewer's click handlers do, and take a snapshot of the state the goldens record.
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';

export const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
export const goldenDir = path.join(repoRoot, 'tests/golden');
export const fixturesDir = path.join(goldenDir, 'fixtures');
export const expectedDir = path.join(goldenDir, 'expected');

// The two upstream stores. The creator store generates the action sequences when goldens are captured.
export const STORES = {
    creator: path.join(repoRoot, 'ICCPlus'),
    viewer: path.join(repoRoot, 'ICCPlus_Viewer'),
};

// ---------------------------------------------------------------------------------------------
// Browser stubs. The store touches window, document, CSS, localStorage and indexedDB at import time
// or while loading a project. None of these affect selection behavior.

function makeElement(tag = 'div') {
    const el = {
        tagName: String(tag).toUpperCase(),
        style: {},
        dataset: {},
        children: [],
        childNodes: [],
        attributes: {},
        innerHTML: '',
        textContent: '',
        sheet: { insertRule() {}, cssRules: [] },
        classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
        setAttribute(k, v) { this.attributes[k] = v; },
        getAttribute(k) { return this.attributes[k] ?? null; },
        removeAttribute(k) { delete this.attributes[k]; },
        appendChild(c) { this.children.push(c); return c; },
        removeChild(c) { return c; },
        remove() {},
        addEventListener() {},
        removeEventListener() {},
        querySelector: () => null,
        querySelectorAll: () => [],
        getBoundingClientRect: () => ({ top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0 }),
        scrollIntoView() {},
        focus() {},
        blur() {},
        closest: () => null,
    };
    return el;
}

let stubsInstalled = false;
export function installBrowserStubs() {
    if (stubsInstalled) return;
    stubsInstalled = true;
    const head = makeElement('head');
    const body = makeElement('body');
    const noop = () => {};
    globalThis.window ??= globalThis;
    globalThis.innerWidth ??= 1280;
    globalThis.innerHeight ??= 800;
    globalThis.addEventListener ??= noop;
    globalThis.removeEventListener ??= noop;
    globalThis.scrollTo ??= noop;
    globalThis.matchMedia ??= () => ({ matches: false, addEventListener: noop, removeEventListener: noop, addListener: noop, removeListener: noop });
    globalThis.requestAnimationFrame ??= (fn) => setTimeout(() => fn(Date.now()), 0);
    globalThis.cancelAnimationFrame ??= (id) => clearTimeout(id);
    globalThis.document ??= {
        head,
        body,
        documentElement: makeElement('html'),
        activeElement: null,
        createElement: (tag) => makeElement(tag),
        createTextNode: (text) => ({ textContent: text }),
        getElementById: () => null,
        getElementsByClassName: () => [],
        getElementsByTagName: () => [],
        querySelector: () => null,
        querySelectorAll: () => [],
        addEventListener: noop,
        removeEventListener: noop,
    };
    globalThis.CSS ??= { supports: () => false, escape: (v) => String(v) };
    const storage = new Map();
    globalThis.localStorage ??= {
        getItem: (k) => (storage.has(k) ? storage.get(k) : null),
        setItem: (k, v) => storage.set(k, String(v)),
        removeItem: (k) => storage.delete(k),
        clear: () => storage.clear(),
    };
}

// ---------------------------------------------------------------------------------------------
// Seeded random numbers. Math.random is replaced so that store code that draws random numbers
// (random activation, generated ids) gives the same result on every run.

export function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
        a = (a + 0x6D2B79F5) >>> 0;
        let t = a;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

export function seedMathRandom(seed) {
    Math.random = mulberry32(seed ^ 0x5EED);
}

export function hashString(s) {
    let h = 2166136261;
    for (let i = 0; i < s.length; i++) {
        h ^= s.charCodeAt(i);
        h = Math.imul(h, 16777619);
    }
    return h >>> 0;
}

// ---------------------------------------------------------------------------------------------

export async function openStore(name) {
    installBrowserStubs();
    const root = STORES[name];
    const require = createRequire(path.join(root, 'package.json'));
    const load = (mod) => import(pathToFileURL(require.resolve(mod)).href);
    const { createServer } = await load('vite');
    const { svelte } = await load('@sveltejs/vite-plugin-svelte');
    const server = await createServer({
        configFile: false,
        root,
        logLevel: 'error',
        plugins: [svelte()],
        resolve: { alias: { $lib: path.join(root, 'src/lib') } },
        server: { middlewareMode: true, hmr: false, ws: false },
        appType: 'custom',
        optimizeDeps: { noDiscovery: true },
    });
    const store = await server.ssrLoadModule('/src/lib/store/store.svelte.ts');
    return new Engine(name, store, server);
}

// Each recorded choice is [selected, count, enabled, visible]. count is the multi-select counter
// (multipleUseVariable) for multi-select choices and null for the rest.
export class Engine {
    constructor(name, store, server) {
        this.name = name;
        this.store = store;
        this.server = server;
    }

    async close() {
        await this.server.close();
    }

    // Loads a project the way the viewer does: removeNulls, AppSchema, then initializeApp.
    async load(projectText) {
        const { removeNulls, AppSchema, initializeApp } = this.store;
        const parsed = AppSchema.safeParse(removeNulls(JSON.parse(projectText)));
        if (!parsed.success) throw new Error(`${this.name}: AppSchema rejected the project: ${parsed.error}`);
        await initializeApp(parsed.data);
    }

    entries() {
        // choiceMap holds every choice and every selectable addon, in project order.
        return [...this.store.choiceMap].map(([id, { choice, row }]) => ({ id, choice, row }));
    }

    isEnabled(choice) {
        // The viewer's definition of an enabled choice or addon (AppObject.svelte, ViewObject.svelte).
        return !!(choice.isActive || this.store.checkRequirements(choice.requireds ?? []));
    }

    isVisible(choice, row) {
        const { app, checkRequirements, getStyling, choiceMap } = this.store;
        // A row whose requirements are not met hides its objects (AppRow.svelte).
        if (!checkRequirements(row.requireds ?? [])) return false;
        const isAddon = typeof choice.parentId !== 'undefined';
        if (!isAddon) {
            // AppObject.svelte, isShown, outside search.
            const filter = getStyling('privateFilterIsOn', row, choice);
            if (choice.isActive) return !filter.selFilterVisibleIsOn;
            if (!this.isEnabled(choice)) return !filter.reqFilterVisibleIsOn;
            return !filter.unselFilterVisibleIsOn;
        }
        // A selectable addon is shown when its parent choice is shown and the sAddons filter in
        // ViewObject.svelte keeps it.
        const parent = choiceMap.get(choice.parentId);
        if (!parent) return false;
        if (!this.isVisible(parent.choice, parent.row)) return false;
        const addon = choice;
        return !!((!row.unselAddonRemoved || addon.isActive)
            && (!row.isResultRow || addon.isActive)
            && (app.showAllAddons > 0 || (!addon.hideAddon || parent.choice.isActive) && (addon.showAddon || checkRequirements(addon.requireds ?? []))));
    }

    snapshot() {
        const { app, activatedMap } = this.store;
        const points = {};
        for (const p of app.pointTypes) points[p.id] = p.startingSum;
        const choices = {};
        for (const { id, choice, row } of this.entries()) {
            choices[id] = [
                !!choice.isActive,
                choice.isSelectableMultiple ? choice.multipleUseVariable ?? 0 : null,
                this.isEnabled(choice),
                this.isVisible(choice, row),
            ];
        }
        const activated = {};
        for (const [id, value] of activatedMap) activated[id] = { ...value };
        return { points, choices, activated };
    }

    // Actions the viewer offers on the current state, with the generator's weights. A click on a
    // choice that is not enabled is still offered (the viewer forwards it to the store, which refuses
    // it), but with a low weight. Multi-select buttons are disabled in the viewer when the choice is
    // not enabled, so they are only offered when it is.
    candidates() {
        const out = [];
        for (const { id, choice, row } of this.entries()) {
            if (row.isInfoRow) continue;
            const isAddon = typeof choice.parentId !== 'undefined';
            const enabled = this.isEnabled(choice);
            if (choice.isSelectableMultiple) {
                const buttonsOn = enabled && !(isAddon && this.store.choiceMap.get(choice.parentId)?.choice.isNotSelectable);
                if (buttonsOn && !choice.isNotSelectable) out.push({ a: { k: '+', id }, w: 6 });
                if (buttonsOn && !choice.selectOnce) out.push({ a: { k: '-', id }, w: 6 });
                if (choice.allowSelectByClick && choice.multipleUseVariable === 0) out.push({ a: { k: 'c', id }, w: 1 });
            } else if (choice.isActive) {
                out.push({ a: { k: 'c', id }, w: 3 });
            } else {
                out.push({ a: { k: 'c', id }, w: enabled ? 5 : 1 });
            }
        }
        return out;
    }

    // Applies one action the way the viewer's handlers do (ViewObject.svelte activateObject and
    // handleCounter, ViewAddon.svelte activateObject and handleCounter). Returns false when the
    // viewer would not call the store at all.
    async apply(action) {
        const { choiceMap, selectObject, deselectObject, selectedOneMore, selectedOneLess, checkRequirements } = this.store;
        const entry = choiceMap.get(action.id);
        if (!entry) throw new Error(`${this.name}: no choice or addon with id ${action.id}`);
        const { choice } = entry;
        let row = entry.row;
        if (row.isInfoRow) return false;
        const options = { linkedObjects: [], isOverDlg: false, isOverImg: false };
        const isAddon = typeof choice.parentId !== 'undefined';
        if (action.k === '+') {
            if (choice.isNotSelectable) return false;
            await selectedOneMore(choice, row, options);
            return true;
        }
        if (action.k === '-') {
            if (choice.selectOnce) return false;
            await selectedOneLess(choice, row, options);
            return true;
        }
        if (isAddon) {
            const parent = choiceMap.get(choice.parentId);
            if (!choice.isSelectable || choice.forcedActivated || !parent || !checkRequirements(parent.choice.requireds ?? [])) return false;
        }
        if (choice.isSelectableMultiple) {
            if (choice.allowSelectByClick && choice.multipleUseVariable === 0) {
                await selectedOneMore(choice, row, options);
                return true;
            }
            return false;
        }
        if (choice.isActive) {
            if (choice.selectOnce || (!isAddon && choice.forcedActivated)) return false;
            await deselectObject(choice, row, options);
            return true;
        }
        if (choice.isNotSelectable) return false;
        await selectObject(choice, row, options);
        return true;
    }
}

// ---------------------------------------------------------------------------------------------
// Golden format. A golden file holds the initial state after loading, and for each sequence the
// actions and, after each action, only the parts of the state that changed since the step before.

export function diffState(prev, next) {
    const d = {};
    for (const key of ['points', 'choices', 'activated']) {
        const part = {};
        const a = prev[key];
        const b = next[key];
        for (const id of Object.keys(b)) if (JSON.stringify(a[id]) !== JSON.stringify(b[id])) part[id] = b[id];
        for (const id of Object.keys(a)) if (!(id in b)) part[id] = null;
        if (Object.keys(part).length > 0) d[key] = part;
    }
    return d;
}

export function applyDiff(prev, d) {
    const next = { points: { ...prev.points }, choices: { ...prev.choices }, activated: { ...prev.activated } };
    for (const key of ['points', 'choices', 'activated']) {
        if (!d[key]) continue;
        for (const [id, v] of Object.entries(d[key])) {
            if (v === null) delete next[key][id];
            else next[key][id] = v;
        }
    }
    return next;
}

// Lists the differences between two full states as readable lines.
export function describeDifferences(expected, actual, limit = 12) {
    const lines = [];
    const fields = ['selected', 'count', 'enabled', 'visible'];
    for (const key of ['points', 'choices', 'activated']) {
        const ids = new Set([...Object.keys(expected[key]), ...Object.keys(actual[key])]);
        for (const id of ids) {
            const e = expected[key][id];
            const a = actual[key][id];
            if (JSON.stringify(e) === JSON.stringify(a)) continue;
            if (key === 'choices' && e && a) {
                for (let i = 0; i < fields.length; i++) {
                    if (e[i] !== a[i]) lines.push(`choice ${id} ${fields[i]}: expected ${JSON.stringify(e[i])}, got ${JSON.stringify(a[i])}`);
                }
            } else if (key === 'points') {
                lines.push(`point type ${id}: expected ${JSON.stringify(e)}, got ${JSON.stringify(a)}`);
            } else {
                lines.push(`${key === 'activated' ? 'activated map' : key} entry ${id}: expected ${JSON.stringify(e) ?? '(absent)'}, got ${JSON.stringify(a) ?? '(absent)'}`);
            }
        }
    }
    if (lines.length > limit) return [...lines.slice(0, limit), `... and ${lines.length - limit} more`];
    return lines;
}

export function formatAction(a) {
    if (a.k === 'c') return `click ${a.id}`;
    if (a.k === '+') return `plus ${a.id}`;
    return `minus ${a.id}`;
}

// Writes a golden file with one sequence step per line, so that a change in behavior shows up in a
// git diff as a change to the lines of the affected steps.
export function serializeGolden(g) {
    const out = [];
    out.push('{');
    out.push(`  "fixture": ${JSON.stringify(g.fixture)},`);
    out.push(`  "format": ${JSON.stringify(g.format)},`);
    out.push(`  "initial": ${JSON.stringify(g.initial)},`);
    out.push('  "sequences": [');
    g.sequences.forEach((s, i) => {
        out.push('    {');
        out.push(`      "seed": ${s.seed},`);
        out.push('      "steps": [');
        s.steps.forEach((st, j) => out.push(`        ${JSON.stringify(st)}${j < s.steps.length - 1 ? ',' : ''}`));
        out.push('      ]');
        out.push(`    }${i < g.sequences.length - 1 ? ',' : ''}`);
    });
    out.push('  ]');
    out.push('}');
    return out.join('\n') + '\n';
}
