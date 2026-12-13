# Review of PLAN.md draft 1 (Fable)

Paths are relative to `/home/jkop/alt-code/ICC-Plus-shared/`. Line numbers for the plan refer to `make-your-icc-plan/PLAN.md`.

## Part 1: adversarial findings, ranked

### 1. Phase 0 cannot be proven behavior-neutral by the harness as the plan claims (PLAN.md:39, :99, :133)

The harness on `ICCPlus` branch `personal` has 16 cases in four case files over two project fixtures (`fixtures/cases-*.json`: 2, 3, 4 and 7 cases). `run.py` drives only the built Viewer. `roundtrip.py` drives the creator's import and export, and compares through `canon.normalize_export`, which drops editor-added defaults and allows a version restamp. So "Project files load and export byte-identical to v2.11.4 for every fixture" (line 39) describes a check the harness does not perform, over a fixture set of two projects. Nothing covers the desktop entry, save slots, BGM, fonts, or the creator UI.

The plan already has the right tool in the wrong place. `tests/multiselect-negative.mjs` on the fork branches loads `store.svelte.ts` through Vite's SSR loader in Node today. T2.1 (golden capture) should run against the unmodified upstream v2.11.4 tree before T0.2 deletes `ICCPlus_Viewer/`, with goldens taken from both the creator store and the viewer store, and then be rerun after every Phase 0 task. As written, T2.1 is blocked only by T0.2 and captures from the "Phase 0 engine", so a regression introduced by the restructure becomes the golden. Recommended order: T2.1 first, then T0.2.

Also, the harness notes (`tools/icc-harness/NOTES.md`) say it was last re-verified on v2.10.4. T0.6's baseline run against v2.11.4 bundles may fail before any fork change, and the plan should budget for that.

### 2. The one-package merge is larger than "viewer-only behavior behind a flag" (PLAN.md:31)

The 166-line store diff is not all viewer-only code. The creator store imports `autoSave`, `categoryMap`, `setShortcut`, `textFonts` from `editor.svelte.ts` (`ICCPlus/src/lib/store/store.svelte.ts:10`) and calls them during project load (around lines 10803 to 11220). `editor.svelte.ts` imports about 30 names back from the store (`editor.svelte.ts:6`), so the two files are already a cycle. Deleting the viewer tree means the viewer bundle pulls `editor.svelte.ts` and its dependencies (zod schemas, tiptap-adjacent code) unless those four imports are inverted into a hook the creator registers. The plan's Risk 2 catches the symptom by bundle size but the spec does not name the fix.

The other differing files are not small either: `App.svelte` differs by 313 lines (the viewer's `App.svelte` is a loading-indicator shell, the creator's is the menu dialog), `app.css` by 291, `types.ts` lags the creator's (missing `barBackgroundImage`, `imageSourceTooltip`, `unselAddonRemoved`, `MenuVariables`). The viewer `index.html` has `#projectSize` and `#indicator` elements that `AppSaveLoad.svelte:545-548` edits at export time; the creator's does not. Three entries need three HTML files, not one config with modes.

T0.2's acceptance "`diff -r` of the built viewer against upstream's `Viewer/` differs only in hashes and branding" cannot pass: minified chunk content changes whenever the module graph changes. Replace it with the golden suite plus the harness.

### 3. The viewer post-build scripts are a user-facing contract, and they depend on the legacy plugin (PLAN.md:32-33)

`ICCPlus_Viewer/build-core.js` generates `js/core.js`, a loader that computes `basePath` from `document.currentScript` and injects every stylesheet and chunk, so authors can host the viewer in a subdirectory. `add-comment.js` inserts the `/*! Delete and replace this part with your project ... */` marker into `app.js` so authors can paste a project in. `build-local-index.js` turns the IIFE local build into a plain `<script>` for `file://` use. These are conventions CYOA authors rely on. The plan says "one post-build script" and "user-visible effects: none" without listing which conventions survive.

`build-core.js` reads `manifest['index-legacy.html']` and `manifest['vite/legacy-polyfills-legacy']` and dereferences `polyfillEntry.file` unconditionally, so it throws once `@vitejs/plugin-legacy` is removed. T0.3 (merge scripts) is ordered before T0.4 (remove legacy); either order the removal first or write the new script without legacy from the start. Also remove `patches/@vitejs+plugin-legacy+8.2.3.patch` (applied by `patch-package` on postinstall) and decide what happens to `public/js/polyfills.js`, which is loaded by every `index.html` independently of the plugin.

T0.2's "within 5 percent of upstream's 3.6 MB" is wrong once legacy goes: 1.3 MB of `web_viewer.zip` is `*-legacy.*` chunks. Measure against the modern chunks only.

### 4. Desktop packaging is underspecified (PLAN.md:30, :35, :36)

`ICCPlus-Desktop` tracks the built creator in git (`js/app.d3103a3b.js`, `css/app.e7eb167a.css`, both zips; see `git ls-files`). The plan does not say whether the fork keeps committing built output under `desktop/` or whether CI copies `dist/desktop/` plus both zips into `desktop/` before `electron-builder` runs. `build.js` lists `web_viewer.zip` and `local_viewer.zip` in `files`, and `server.js` serves them, so the zips need to land in two places.

Rebranding touches more than branding. `build.js` `productName: 'ICC Plus 2'` determines Electron's `userData` path, which holds the Chromium profile and therefore the IndexedDB that `main.js` lines 36-40 and 145-170 migrate into. Renaming the product moves that directory, so anyone with upstream Desktop data who installs the fork sees an empty app. `main.js:12` fixes `PORT = 42007`; upstream's app and the fork cannot run at the same time, and the fork shows "Port In Use" (`main.js:91`). Neither is in the plan or its assumptions.

Version is stored in three places with no single source: `ICCPlus/package.json`, `desktop/package.json` (electron-builder reads it), and `appVersion` at `store.svelte.ts:11` (`InfoMain.svelte` and `App.svelte` also carry hard-coded dates). The release workflow should fail if these disagree with the tag.

### 5. Store split acceptance is unachievable as written (PLAN.md:119, :136)

"No function body changed except imports and exports" conflicts with ESM. The store has 16 top-level `let` bindings that functions reassign (`audioContext`, `initPromise`, `dbInstance`, `isActivating`, `requestId`, and `export let buildAbortController` at line 1114). An importing module cannot assign to an imported binding, so moving a function that writes one of these into another module requires either leaving the function behind or wrapping the state in an object. Say which, and allow that body change in the acceptance.

The `$state` concern is smaller than the plan suggests: the 16 `export const ... = $state(...)` bindings are objects mutated in place, which works across `.svelte.ts` modules. The larger hazard is module cycles with top-level evaluation: `store.svelte.ts:823` runs `rowMap.set(app.backpack[0].id, ...)` at import time, and `optimizedSearchables` (line 821) is a top-level `$derived` over `app`. Once the file is eight modules, evaluation order is set by the import graph and a wrong order throws a TDZ error at load. The plan should require that no top-level statement reads a binding from a sibling module, or that all module-level state sits in one leaf module with no imports.

### 6. Phase ordering puts behavior changes before the suite that would catch them (PLAN.md:48, :111, :113, :159)

T1.3 and T1.4 change engine behavior with only the 16 harness cases as a net, and Phase 1 is not gated on T2.1. If T2.1 runs after T1.4 lands, "the unmodified Phase 0 engine" has to be recovered from a tag. The fix branches are also stacked, not parallel (`fix-negative-multiselect-requirements` contains the other two), and they touch both trees, so T1.4 is one rebase, not three.

### 7. Smaller factual errors

- PLAN.md:32 says five Vite configs and lists four. There are four.
- PLAN.md:37: Node on this machine is v22.23.2 on PATH (`~/.local/node/bin/node`) and v18.19.1 at `/usr/bin/node`, not v12. Python for the harness remains reasonable, but not for this reason.
- PLAN.md:95: Vite 8's default target is `baseline-widely-available` (roughly Chrome 107, Safari 16, Firefox 104), not ES2020. An inline detector must itself be ES5 to run where it matters.
- PLAN.md:35: the migration is at `main.js` lines 36-40, 99, and 145-170, not a single 36-156 block.
- PLAN.md:99: `--app-dir` already exists in `run.py:42`; T0.6 is mostly a baseline run.
- Phase 1 (PLAN.md:45): the skill notes that `isSelectableMultiple` names two engines, keyed by `isMultipleUseVariable` versus `multipleScoreId` (`.claude/skills/editing-icc-projects/SKILL.md:157`). The option table needs a column per engine, or two tables.

## Part 2: assumptions Jacob did not specify and the plan does not list

Significant, decide before Phase 0:

1. Desktop product name and `appId` change, moving `userData` and orphaning upstream Desktop data. Alternative: keep `productName` and migrate, or document the loss.
2. Desktop port stays 42007, so the fork and upstream cannot coexist.
3. Built desktop output stops being committed; CI assembles `desktop/` from `dist/desktop/`.
4. T2.1 goldens are taken from the restructured tree, not from upstream's two stores.
5. The viewer's `core.js` loader, `/*! Delete and replace ... */` marker and `file://` local build survive the script merge.
6. `public/js/polyfills.js` is kept after the legacy bundle is dropped.
7. The browser-notice detector is ES5 inline, and the floor is Vite 8's default rather than ES2020.
8. The multi-select option table covers both counter engines.
9. A single version source replaces three hand-edited values.

Less significant, worth a line in the Assumptions section:

10. The Desktop subtree imports its full history including committed bundles (several MB).
11. Harness fixtures stay at two projects; sample projects are the only planned growth.
12. The `patches/` directory and `patch-package` postinstall are kept.
13. Cloudflare Pages layout mirrors upstream's built repo (creator at root, `Viewer/` subdirectory) so existing viewer URLs keep their shape.
14. `window.debugApp` remains on `window` in production builds of both creator and viewer.
15. The viewer's lagging `types.ts` is discarded in favor of the creator's.
