[P1] “The golden suite must stay green after every move” is ordered after the risky behavior change.

Phase 2 captures behavior only after Phase 1 has already changed the engine. The plan therefore has no immutable Phase 0 reference for distinguishing a store-split regression from the intended lockout semantics. T0.6’s harness check does not preserve such an artifact.

Fix: build and retain a versioned Phase 0 reference bundle, then run the golden suite against both that bundle and the post-split implementation before and after each module move.

[P1] “run every case file … against upstream v2.11.4 bundles and the Phase 0 bundles” does not verify the multi-select behavior being changed.

The repository’s harness documentation states that the stock harness cannot click multi-select `+`/`−` controls or addons. Its normal driver enumerates ordinary `row.objects`; it cannot exercise many Function-tab options, especially selectable addons. The direct Node suite also bypasses Svelte rendering, viewer load behavior, and editor lockouts.

Fix: make the multi-select-capable drivers first-class copied test infrastructure, and require cases covering `+`/`−`, selectable addons, load-time warnings, editor clearing/confirmation, and viewer rendering.

[P1] “One Vite package with three build entries” plus “`electron-builder` on three OSes” leaves an unimplemented artifact boundary.

The current Electron package expects `js/`, `css/`, fonts, `index.html`, `main.js`, and viewer ZIPs at the desktop package root. The current Vite desktop build writes to `ICCPlus/dist/desktop`, while electron-builder packages the separate desktop tree. No task specifies copying/staging the unified build output into the desktop package before electron-builder runs. The claimed fixed-filename contract does not solve this path mismatch.

Fix: define the exact staging directory and make the build produce it deterministically; add an acceptance check that runs electron-builder from a clean checkout and verifies the packaged app loads the generated files and ZIPs.

[P2] “The three existing fix branches … land here” is not an executable integration instruction.

Repository history shows the branches are cumulative: `fix-negative-multiselect-multiplier` already contains the undo branch, and `fix-negative-multiselect-requirements` already contains both earlier fixes. Applying all three independently will duplicate commits or create conflicts, while the plan does not specify which tip represents the intended combined change.

Fix: identify the requirements branch as the cumulative integration point, or specify an explicit merge/cherry-pick order and conflict-resolution rule. Also resolve the plan’s own reservation that the multiplier rule may be unintended before landing it.

Overall assessment: needs revision before execution.
