### [P1] The 2.11.3 cutoff can overwrite edits made in 2.11.0–2.11.2

> “needsRequirementMigration(source): true for legacy versions below 2.11.3.”  
> “The conversion is unchanged.”

Upstream 2.11.1 already lets authors edit `operator` and `reqPoints` directly, as verified in commit `56e341e`. The proposed conversion overwrites both from `selFromOperators` and `selNum` whenever those fields survive. It can therefore replace a saved edit with stale defaults, then stamp the altered project as fork format. Define how to handle each field when old and new values disagree. Test both an old requirement that needs repair and an edited requirement that must survive, including the nested 2.11.2 case. If those cases cannot be distinguished reliably, make the fallback an explicit compatibility decision before implementation. [Requirement conversion](/home/jkop/alt-code/ICC-Plus-shared/Make-Your-ICC/.claude/worktrees/t0.8-version-scheme/ICCPlus/src/lib/store/store.svelte.ts:10187)

### [P1] Legacy fragment imports can be saved as fork data before their scores are migrated

> “Pass the source to the eight migrateReq calls.”  
> “The data in memory is in the current format then.”

A working `.row` import can bring in a pre-2.10 score with `isNotRecalculatable` set. `importData` never applies the matching `isNotRecalculateSelf` conversion. Today the full-project loader applies it on the next load. Under the plan, the imported row is saved inside a fork project, so the next load skips the conversion and the score can recalculate when its own choice changes. Migrate scores using the fragment’s source version before insertion. Include requirements on selectable-addon scores in that traversal. The current full-project loader checks those scores’ recalculation flag but never calls `migrateReq` on their requirements before stamping. Add an import → save → reopen test that exercises score behavior. [Row import](/home/jkop/alt-code/ICC-Plus-shared/Make-Your-ICC/.claude/worktrees/t0.8-version-scheme/ICCPlus/src/lib/store/editor.svelte.ts:658) · [Addon-score loading](/home/jkop/alt-code/ICC-Plus-shared/Make-Your-ICC/.claude/worktrees/t0.8-version-scheme/ICCPlus/src/lib/store/store.svelte.ts:10646)

### [P1] The exported viewers can undo the migration fix

> “Rebuild them in the CI staging work before the first release.”  
> “Check both keys in … a viewer export with and without separate images.”

`exportWithViewer` fetches the checked-in viewer ZIPs and inserts the project into them. Both ZIPs currently contain a loader that reads `.appVersion` and falls back to `1.18.9`. An export can contain both correct keys and still reset edited requirements when opened. Make rebuilt viewer archives and staged desktop assets a prerequisite for shipping any build with the new writers. Open the actual web and local exports and verify that an edited requirement and an unchecked `isNotRecalculateSelf` survive. [Viewer export](/home/jkop/alt-code/ICC-Plus-shared/Make-Your-ICC/.claude/worktrees/t0.8-version-scheme/ICCPlus/src/lib/creator/AppSaveLoad.svelte:530) · [Desktop packaging](/home/jkop/alt-code/ICC-Plus-shared/Make-Your-ICC/.claude/worktrees/t0.8-version-scheme/desktop/build.js:19)

### [P2] Three fragment formats have no round-trippable place for the new keys

> “editor.svelte.ts, exportData: write both keys.”  
> “Requirement, score and addon exports appear not to import. … Recommended: a separate issue.”

This mismatch is confirmed in the code. `exportData` spreads arrays into objects with numeric keys, while the `.req`, `.score`, and `.addon` importers require arrays. Stamping the existing object leaves it unreadable. Writing a bare JSON array leaves nowhere to serialize its version metadata, so a future reimport would be treated as legacy. If these formats are in scope, define a versioned envelope and retain reads of legacy bare arrays. Otherwise, explicitly defer those three formats and narrow the writer and importer changes accordingly. [Exporter](/home/jkop/alt-code/ICC-Plus-shared/Make-Your-ICC/.claude/worktrees/t0.8-version-scheme/ICCPlus/src/lib/store/editor.svelte.ts:426) · [Array importers](/home/jkop/alt-code/ICC-Plus-shared/Make-Your-ICC/.claude/worktrees/t0.8-version-scheme/ICCPlus/src/lib/store/editor.svelte.ts:958)

### [P2] The golden verification step lacks a branch dependency and expected results

> “Add at least one fork-format fixture and one 2.11.x fixture.”  
> “Do not run it with --update for this work.”

The golden suite is absent from this worktree. On `t0.3-reference-capture`, its runner also fails on any fixture without a corresponding expected file. The plan leaves both the integration point and the source of the new expected results implicit. Make the combined branch and `__APP_VERSION__` fix prerequisites for verification. Put the new format cases in dedicated store tests with explicit assertions, and replay the existing goldens unchanged.

**Overall assessment: needs revision.** Resolve the migration precedence, migrate legacy fragments before saving them, and verify the behavior of the shipped bundles. Baseline test execution was limited by the read-only workspace. The version test confirmed that its temporary-directory cases require filesystem writes.

Codex session ID: 01a2c40f-65c1-7053-9d33-75a1420a32b8
Resume in Codex: codex resume 01a2c40f-65c1-7053-9d33-75a1420a32b8
