# Make-Your-ICC project plan

Draft 2, 2026-12-13. Revised after adversarial reviews by a Fable agent (`review-fable.md`) and by GPT through codex. Paths are relative to `/home/jkop/alt-code/ICC-Plus-shared/` unless stated otherwise. Facts were checked against the working trees at upstream v2.11.4.

## Decisions for Jacob

Decided 2026-12-13: Jacob accepted all six recommendations below. Falling back to another port when the fixed one is taken is wanted later, not in v1.

1. Desktop product name and appId. Renaming `productName` in `desktop/build.js` moves Electron's `userData` directory, so a user with upstream Desktop data who installs the fork starts empty. Recommendation: rename (`Make-Your-ICC`, `com.makeyouricc.app`) and ship a one-time "import from ICC Plus 2 desktop" that reads the upstream `userData` path, since the IndexedDB migration code in `main.js` already handles an export and import of that store.
2. Desktop port. `main.js:12` fixes port 42007, so the fork and upstream desktop cannot run at the same time. Recommendation: change to a new fixed port.
3. Multiplier rule. The `fix-negative-multiselect-multiplier` branch changes which multiplier applies below 0. Recommendation: land undo and requirements first and leave the multiplier branch unmerged until the Phase 3 rule for scores is written.
4. Viewer author conventions. The viewer build produces `js/core.js` (a loader that finds its own base path so the viewer works from a subdirectory), the `/*! Delete and replace this part with your project ... */` marker in `app.js` from `add-comment.js`, and a `file://` local build. Recommendation: all three survive unchanged in Phase 0, since existing authors' hosting instructions depend on them.
5. Browser floor. Vite 8's default target is `baseline-widely-available` (about Chrome 107, Safari 16, Firefox 104, 2022 browsers). Recommendation: accept that floor and write the notice detector in ES5 so it runs on the browsers it is meant for.
6. Built desktop output. Upstream commits built bundles into the Desktop repo. Recommendation: do not commit them; CI stages them into `desktop/` before electron-builder (task T0.7).

## 1. Goals and non-goals

Goals:

1. A hard fork of ICC Plus 2 named Make-Your-ICC, on the PDV-designer GitHub account, that Jacob maintains without upstream's approval.
2. One repository and one source package instead of three repositories and two near-identical source trees.
3. A test layer that makes engine changes safe: a golden behavior-capture suite over the store, the Playwright harness for end-to-end checks, and a unit suite.
4. Defined, implemented and tested semantics for multi-select choices across the Function tab options, starting with lockouts and ending with per-option rules.
5. Sample projects and reference material for "how do I" questions, building on `.claude/skills/editing-icc-projects/SKILL.md`.
6. A repeatable procedure for reading each upstream release and porting what is worth porting.

Non-goals:

1. Merging upstream git history after the fork point. Upstream commits one squashed commit per release (v2.11.0 changed 5,065 lines of the store). Releases are read, not merged.
2. Loading fork-authored project files in upstream, or reading fields upstream adds after the fork point.
3. Supporting browsers below Vite's default target.
4. A desktop viewer. The desktop package ships the creator only.
5. Rewriting the creator UI beyond what the engine work requires.

## 2. Phases, specs and user-visible effects

### Phase 0: fork, reference capture, restructure, build and release

Spec:

- New repository `PDV-designer/Make-Your-ICC`, created from the full `ICC-Plus-Svelte` history, with `ICCPlus-Desktop` added as a subtree under `desktop/` (its history includes several MB of committed bundles; accepted). The ICCPlus built-bundle repository is not imported. Test infrastructure is copied in as files: the harness and fixtures from the ICCPlus `personal` branch (`ICCPlus/tools/icc-harness/`, `ICCPlus/fixtures/`), and the multi-select and addon drivers from `project-moon-jump/work/engine/` (`run_multi.py`, `run_ms.py`, `run_addon.py`, `run_multitier.py`, the `build_*.py` fixture generators and the `cases-*.json` files). The stock harness `run.py` can only select and deselect single choices; the moon-jump drivers press multi-select plus and minus and select addons, and they are the only end-to-end coverage of the behavior this fork is about.
- Reference capture before any restructure. A tag `upstream-v2.11.4` marks the fork point. A golden suite loads both unmodified stores (`ICCPlus/src/lib/store/store.svelte.ts` and `ICCPlus_Viewer/src/lib/store/store.svelte.ts`) through Vite's SSR loader, the way `tests/multiselect-negative.mjs` on the fix branches does, runs every fixture project through generated select, deselect, plus and minus sequences, and records point totals, per-choice selected, enabled and visible state, and the activated map. Upstream's built v2.11.4 bundles (creator, `Viewer/`, `LocalViewer/`, both zips) are attached to a GitHub release on that tag so the harness can run against them later.
- One Vite package (the current `ICC-Plus-Svelte/ICCPlus/`) with three entries and three HTML files: creator, web viewer, local viewer. The viewer's `index.html` keeps its `#projectSize` and `#indicator` elements, which `src/lib/creator/AppSaveLoad.svelte:545-548` edits at export time. `ICC-Plus-Svelte/ICCPlus_Viewer/` is deleted; its `types.ts` lags the creator's and is discarded. Current state: 98 identical files, 10 differing, 166 changed lines in the 11,624-line store, 313 in `App.svelte`, 291 in `app.css`.
- Import inversion. The creator store imports `autoSave`, `categoryMap`, `setShortcut`, `textFonts` from `editor.svelte.ts` (`store.svelte.ts:10`) and `editor.svelte.ts` imports about 30 names back, so the two are a cycle. The viewer entry would pull `editor.svelte.ts` and its dependencies. The store exposes hooks that the creator entry registers; the viewer entry registers none. A CI check fails if the viewer chunk contains `editor.svelte`, `Tiptap`, or creator component names.
- Viewer-only behavior (default screen, `externalImages` and `hasAvif` collection, settings read from localStorage, `isAvif`) is selected by entry module, not by runtime detection.
- Legacy removal and build consolidation in one task: remove `@vitejs/plugin-legacy`, `core-js`, and `patches/@vitejs+plugin-legacy+8.2.3.patch` (the other seven `patches/` files and `patch-package` stay); rewrite the viewer post-build step without the legacy manifest entries that `build-core.js` dereferences unconditionally. `core.js`, the replace marker and the `file://` build survive. `public/js/polyfills.js` is kept until someone checks what it polyfills. Four Vite configs (`vite.config.ts`, `vite.config.desktop.ts`, viewer `vite.config.ts`, `vite.config.local.ts`) become one config with modes. One post-build script produces `web_viewer.zip` and `local_viewer.zip` into the creator's public folder, where `AppSaveLoad.svelte:532` fetches them.
- Browser notice: an ES5 inline script in each `index.html` tests for features at the Vite 8 default floor and, on failure, shows a non-blocking notice saying the browser is not supported, the interactive may not work properly, and the browser should be updated for security reasons.
- Rebranding: `src/App.svelte` start dialog (upstream repo links, Ko-fi, title), `desktop/main.js` auto-updater feed, `desktop/build.js` publish target, `productName` and `appId` per decision 1, port per decision 2, package names, `<title>` strings. Upstream's changelog stays visible in the Information screen with fork entries above it.
- Single version source: `package.json` at the root is read by the build to set `appVersion` (`store.svelte.ts:11`) and `desktop/package.json`; the release workflow fails if the tag disagrees.
- Desktop staging: CI copies `dist/desktop/` and both zips into `desktop/` before electron-builder; the fixed file names from `vite.config.desktop.ts` (`js/app.d3103a3b.js` and others) and `desktop/index.html` are kept so the wrapper is release-independent. The IndexedDB migration (`main.js` lines 36 to 40, 99, 145 to 170) is kept.
- Release workflow: build all entries, run the golden suite and the harness, deploy to Cloudflare Pages with the creator at the root and the viewer under `Viewer/` so URL shapes match upstream's, per-branch previews, electron-builder on Linux, Windows and macOS (unsigned, as upstream's `.github/workflows/build.yml` does with `CSC_IDENTITY_AUTO_DISCOVERY: false`), artifacts on the fork's releases. CI uses Node 22, which is also the Node on Jacob's PATH (v22.23.2; `/usr/bin/node` is v18). The harness stays Python and uv because it already works.

User-visible effects: branding, the removed legacy fallback, the browser notice, the desktop name and port. Everything else is held equal by the golden suite (same results from the restructured store as from both upstream stores) and by the harness and moon-jump drivers run against the new bundles and the tagged upstream bundles.

### Phase 1: multi-select lockouts

Spec:

- A table with one row per Function tab option (fields of `ChoiceFunc` in `src/lib/store/types.ts:473`; toggles in `src/lib/creator/EditObject.svelte` from line 226) and one column per counter engine: the per-choice counter (`isMultipleUseVariable`) and the point-type counter (`multipleScoreId`), as the skill documents at `SKILL.md:157`. Each cell is `defined`, `locked` or `pending`. Phase 1 locks every option with no defined meaning for a count other than 0 or 1.
- Editor: on a multi-select choice, locked options are disabled with a tooltip. Turning multi-select on when locked options are set shows a confirmation naming them; confirming clears them.
- Engine: a locked option set on a multi-select choice in a loaded project is ignored. A load-time warning in creator and viewer lists each affected choice by title and id with the ignored options. Fields are preserved in the file.
- Fix branches land in order: `fix-negative-multiselect-undo` (commits 4f6592e, 0ba1195), then `fix-negative-multiselect-requirements` (0678268, 08ac6b6, stacked on undo), with `tests/multiselect-negative.mjs` folded into the golden suite. `fix-negative-multiselect-multiplier` (03b0f37, a5aed5a, also stacked on undo and independent of requirements) waits for decision 3. Each landing updates the goldens deliberately, with the diff reviewed.

User-visible effects: combinations upstream allowed are refused in the editor, and projects using them get a warning and a no-op for those options. This is the first behavioral divergence, and it happens after the reference capture.

### Phase 2: store split

Spec:

- The store (11,624 lines, 146 top-level functions) is split into modules by concern: requirements, scores, discounts, activation, selection entry points, persistence and save slots, media, project load. `editor.svelte.ts` (1,667 lines) stays as the creator-only store.
- Module-level state: the 16 `let` bindings that functions reassign (`audioContext`, `initPromise`, `dbInstance`, `isActivating`, `requestId`, `export let buildAbortController` at line 1114, and others) become fields of a state object or get setters, since ESM imports cannot be assigned. The `export const ... = $state(...)` objects are mutated in place and move as they are.
- Evaluation order: `store.svelte.ts:821` is a top-level `$derived` over `app` and line 823 runs `rowMap.set(app.backpack[0].id, ...)` at import time. All module-level state goes in one leaf module with no imports from siblings, and no other module runs top-level statements that read sibling bindings.

User-visible effects: none. Judged by the golden suite and harness.

### Phase 3: multi-select semantics and sample projects

Spec:

- Per option and engine cell marked `locked` or `pending`: a written rule for counts above 1 and below 0, or a decision to stay locked; implementation with unit tests; the cell moves to `defined`; the editor lockout is removed.
- A sample project per defined rule with a harness case asserting totals and states, using the moon-jump drivers. Sample projects are the examples for the "how do I" material and live in the fork repository.
- Reference material: one entry per option with rule, sample, and verified status, in the style of the skill's "Harness-verified versus read-from-code" section. Authorship of human-facing prose is deferred.

User-visible effects: locked features become available with defined behavior. Upstream-authored projects relying on undefined behavior may compute different totals; the Phase 1 warning identifies them.

### Ongoing: upstream mining

Per upstream release: fetch and diff the new tag against the previous one; read the new entry in `src/lib/information/InfoMain.svelte` (entries have titles like `v2.11.4 / date`, from about line 226); decide port, skip, or already different per item; open one issue per port with the diff hunk; record the list on a tracking issue. A candidate for a skill after two runs.

## 3. Task breakdown

One GitHub Issue per task. "Reserved" lists decisions Jacob makes. `needs-design` tasks are daytime work.

### Phase 0

T0.1 Create the repository. Spec: history import, Desktop subtree, upstream as read-only remote, tag `upstream-v2.11.4` with upstream's built bundles attached as a release. Acceptance: `git log --follow src/lib/store/store.svelte.ts` shows upstream history; `git log desktop/main.js` shows Desktop history; the release holds creator, `Viewer/`, `LocalViewer/` and both zips. Blocked by: none. Reserved: repo description, visibility.

T0.2 Test infrastructure import and baseline. Spec: copy the harness, fixtures, and moon-jump drivers and case files into `tests/e2e/`; run every case against the tagged upstream bundles. Acceptance: a recorded baseline result per case file. The harness notes were last re-verified on v2.10.4, so failures here are baseline findings, not regressions; budget for selector fixes. Blocked by: T0.1.

T0.3 Golden reference capture. Spec per section 2. Acceptance: goldens from the creator store and the viewer store agree with each other; the suite runs in under 60 seconds; a deliberate one-line change to `checkPoints` fails it. Blocked by: T0.1. Gates: T0.4, T1.3, T1.4, Phase 2.

T0.4 Single package, three entries, import inversion. Spec per section 2. Acceptance: golden suite green against the merged store; harness and moon-jump cases match the T0.2 baseline against the new bundles; CI chunk-content check passes; modern viewer chunks within 5 percent of upstream's modern chunks (about 2.35 MB uncompressed, after excluding the 1.32 MB of `*-legacy.*` files in `web_viewer.zip`). Blocked by: T0.2, T0.3.

T0.5 Legacy removal, build consolidation, browser notice. Spec per section 2. Acceptance: one `npm run build` produces creator, desktop, web viewer, local viewer and both zips; no `*-legacy.*` in `dist/`; `core.js` resolves its base path from a subdirectory in a harness case; the replace marker is present in viewer `app.js`; the local viewer loads over `file://` in Playwright; the harness roundtrip export succeeds; the notice appears when the detector is forced to fail and never otherwise. Blocked by: T0.4. Reserved: decisions 4 and 5.

T0.6 Rebrand and single version source. Spec per section 2. Acceptance: `grep -r wahaha303` over source and `desktop/` returns only LICENSE and changelog history; the build fails on a version mismatch. Blocked by: T0.1. Reserved: decisions 1 and 2, start-dialog wording.

T0.7 Desktop staging and CI. Spec: workflow stages `dist/desktop/` and zips into `desktop/`, builds on three OSes, publishes artifacts; Pages deploy with the upstream URL layout and branch previews. Acceptance: a tag push yields a Pages deploy and three desktop artifacts; a PR yields a preview URL; `desktop/` holds no committed bundles. Blocked by: T0.5, T0.6. Reserved: decision 6, Cloudflare project name.

T0.8 Desktop auto-update and data import smoke test. Acceptance: a Linux AppImage from one tag updates to the next; the upstream-data import from decision 1 works on a machine with upstream Desktop data, recorded in the issue. Blocked by: T0.7.

### Phase 1

T1.1 Option table. `needs-design`. Spec: both engines, every option, with recommended classifications derived from the 115 `isSelectableMultiple` checks in the store. Acceptance: Jacob approves. Reserved: the classification.

T1.2 Editor lockouts. Acceptance: Playwright cases for the disabled state, the confirmation, and the clearing. Blocked by: T1.1.

T1.3 Engine ignore-with-warning. Acceptance: a fixture with every locked option set on multi-select choices under both engines; moon-jump driver cases showing each option is a no-op after plus and minus presses; a case asserting the warning text in creator and viewer; goldens updated deliberately. Blocked by: T0.3, T1.1.

T1.4 Land undo and requirements fixes. Acceptance: the `multiselect-negative.mjs` scenarios pass inside the golden suite; the golden diff contains only the below-0 scenarios. Blocked by: T0.3, T0.4. Reserved: decision 3 for the multiplier branch, which gets its own issue once decided.

### Phase 2

T2.1 Module boundaries and state module. `needs-design`. Spec: the module list, the leaf state module, the treatment of the 16 reassigned bindings. Blocked by: T0.5, T1.4.

T2.2 to T2.8 One module per issue in the order requirements, scores, discounts, activation, selection, persistence, media and load. Acceptance per issue: goldens, harness and `svelte-check` green; bodies unchanged except the rewrites for reassigned bindings; no new top-level statement reads a sibling binding. Blocked by: the previous one.

### Phase 3

T3.0 Reference material structure. `needs-design`. Reserved: authorship division.

T3.n One issue per option-engine cell. `needs-design` each. Blocked by: T2.8, T1.1. Reserved: the rule.

### Ongoing

TU.n One tracking issue per upstream release.

## 4. Risks and mitigations

1. The restructure changes behavior unnoticed. Mitigation: goldens captured from both unmodified upstream stores (T0.3) before any file moves; harness baseline (T0.2) against tagged upstream bundles.
2. Creator code leaks into the viewer bundle. Mitigation: import inversion is its own acceptance item in T0.4 with a CI chunk-content check and a size bound.
3. Desktop auto-update crossover between fork and upstream. Mitigation: distinct feed, `appId` and port (decisions 1 and 2); T0.8 verifies.
4. Users lose desktop data on the rename. Mitigation: the import step in decision 1; T0.8 verifies on real data.
5. Store split breaks at load from module cycles or TDZ errors. Mitigation: the leaf state module rule and the per-module order in T2.2 to T2.8, each gated on goldens.
6. The viewer post-build rewrite breaks authors' hosting. Mitigation: the three conventions are acceptance items in T0.5.
7. Upstream adds project fields the fork does not read. Mitigation: unknown fields preserved on save; the T1.3 warning also reports unknown fields by count.
8. The harness depends on `window.debugApp` (`src/App.svelte:129`, viewer `App.svelte:260`). Mitigation: the fork owns the hook; it stays on `window` in production builds and is tested.
9. Jacob's time gates every `needs-design` task. Mitigation: T1.1 and T2.1 are written as proposals with recommendations.
10. Unsigned Windows and macOS builds. Mitigation: ship unsigned with a release note, as upstream does.

## 5. Assumptions

Behaviors and requirements treated as intended that Jacob did not specify:

1. The repository keeps upstream's full git history rather than a snapshot, and the Desktop subtree brings its committed bundles.
2. The ICCPlus built-bundle repository is not imported; the harness, fixtures and moon-jump drivers are copied as files, and the `personal` branch workflow ends.
3. Harness fixtures stay at the current two projects plus the moon-jump fixtures; sample projects are the only planned growth.
4. The harness stays Python and uv.
5. The browser notice is non-blocking, the detector is ES5, and the floor is Vite 8's default (decision 5).
6. `public/js/polyfills.js` is kept; the seven non-legacy `patches/` files and `patch-package` stay.
7. The `core.js` loader, the replace marker and the `file://` local build survive (decision 4).
8. Lockouts and the load-time warning apply in the viewer as well as the creator.
9. Turning multi-select on with locked options set asks for confirmation and clears them, rather than refusing.
10. The undo and requirements fixes land as written; the multiplier waits (decision 3).
11. The store split moves code and only rewrites what reassigned bindings require; semantic changes wait for Phase 3.
12. Goldens and unit tests run the store in Node through Vite's SSR loader, not in a browser.
13. Goldens are taken from both upstream stores before the viewer tree is deleted, and every later engine change updates them deliberately.
14. The viewer's lagging `types.ts` is discarded for the creator's.
15. Sample projects live in the fork repository, not in `ICC-Plus-shared/`.
16. The editing-icc-projects skill keeps describing upstream's bundles until the fork is stable, then is updated.
17. Upstream's changelog stays visible with fork entries above it.
18. Phase order is 0, 1, 2, 3; lockouts ship before the store split, but after the golden suite exists.
19. Cloudflare Pages hosts creator and viewer in one project with upstream's URL layout.
20. Built desktop output is not committed (decision 6); the fixed-filename contract and IndexedDB migration are kept.
21. Desktop product name, appId and port change (decisions 1 and 2), with a data import step.
22. One version source replaces three hand-edited values.
23. The option table covers both counter engines.
24. `window.debugApp` remains in production builds of both entries.
25. macOS builds continue, unsigned.
