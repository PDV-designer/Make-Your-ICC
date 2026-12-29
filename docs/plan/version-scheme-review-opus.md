# Assumption and correctness review of version-scheme.md (Opus 5, 2026-12-29)

## Problems to fix in the plan

1. Imported legacy scores would never get the 2.10 migration. importData (ICCPlus/src/lib/store/editor.svelte.ts, about 545-1010) calls migrateReq but never sets isNotRecalculateSelf. Today a later reload corrects this because the loader always runs both migrations. Under the plan the project is saved as a fork file, so the reload skips it. Fix: apply needsRecalculateMigration to scores in importData, with a test. Smaller case of the same kind: app.tmpRequired and app.tmpScore (clipboard) are stored on app, not in keysToRemove, and not migrated by initializeApp.

2. A pre-2.0 branch is missing from the removal table: the four design importers accept a file with no `styling` wrapper (AppDesign.svelte:165, AppRowSettings.svelte:259, AppObjectSettings.svelte:203, Features/AppPrivateDesign.svelte:143 under ICCPlus/src/lib/creator). The 2.0.0 source (commit 0572e17) already exports {version, styling} in all four.

3. "First seen" for the word replaceText default is wrong: it is 14cbafd (v2.8.8), not 2.1.0. Keeping it is still right. Other rows checked with git log -S match the plan.

4. "Always resolve from the loaded file, never from app" needs a viewer exception: ICCPlus_Viewer/src/App.svelte:184-185 and 234-235 call initializeApp with a copy of app when project.json is missing (embedded project in local viewers). It works because the export replaces the whole literal, so an embedded legacy project has no legacy-version. State and test it. That path skips removeNulls and AppSchema, so resolveProjectVersion must handle null values itself.

## Assumptions the issue never specified

Significant (user should decide):
- Using the file's own version for the 2.10 and 2.11 checks (changes results for 2.10+ files vs upstream).
- The 2.11.3 threshold instead of 2.11.0; cost: files from 2.11.0 to 2.11.2 are migrated again, resetting edits made in those versions.
- Pre-2.0 files load with wrong styling or broken references and no message. Also undefined: a file whose version is present but below 2.0.0 (1.9.0, 2.0.0-beta) is treated as legacy and gets the 2.x migrations.
- Marking the upstream-v2.11.4 release as a prerelease (outward-facing). desktop/main.js:75-83 reads this repo's releases without allowPrerelease.

Moderate:
- Keeping uncertain migrations (private*IsOn, idOfAllowChoice, old autosave import).
- Leaving kept 2.x shape conversions ungated so they also run on fork files.
- Restamping app in memory right after load.
- Dev builds at 2.11.4 will not update to 0.8.1; testers reinstall.
- No warning for fork files newer than the app.
- Rebuilding the bundled viewer zips is left to other work with "before the first release" as the deadline.

Routine: separate projectVersion.ts copied into both packages with an identity test; empty migrateForkProject hook; writing both keys into all exports; permissive schema types, empty or non-string version treated as 2.0.0; presence of legacy-version as the only fork test; fixing desktop/package-lock.json; changelog, README, Node 22.18 minimum; a test that fails if the root version is 2.x; pre-2.0 removal in its own commit.

## Correctness checks

(a) tempApp.appVersion read but never set: confirmed in both stores (creator 10352, 10431, 10494, 10562, 10640, 10649, 10771; viewer 10334, 10421, 10484, 10552, 10638, 10647, 10769).

(b) Requirement migration is unsafe to repeat after an edit: confirmed by running the extracted functions. A selFromRows requirement with operator '5', reqPoints 7, selNum 1, selFromOperators '1' became operator '2', reqPoints 1. A second run on unedited migrated data changes nothing, so "not idempotent" would be too broad; the loss needs an edit or a requirement created in 2.11 (AppRequirement.svelte:214-215, 238-239 set selNum 1 and selFromOperators '1'; the editor binds only operator and reqPoints).

(c) AppSchema is z.looseObject in both stores: confirmed (creator 9952, viewer 9932).

(d) Pre-2.0 rows. The 2.0.0 source is commit 0572e17. Every conversion searched for was already in the first 2.x commit d572c49 (2.0.0-beta-0.9.3), so a 1.x file loaded and saved by 2.0.0 was already converted. Times-10 radius: confirmed. pointTypeToMultiply and startingSumAt* arrays: confirmed. fadeTransitionTime: supported, but the 2.0.0 Choice type still declares fadeTransitionTime and the branch tests fadeTransitionIsOn, which no 2.0.0 code sets. Group ids and element arrays: confirmed. Addon template: supported (AppObject.svelte:1921 writes 1), not tested with a real 2.0.x file. initValue: supported but weaker; removeNulls plus JSON NaN-to-null could drop it, so keeping the one-line fallback is low risk.

(e) tests/golden/lib.mjs on t0.3-reference-capture defines no __APP_VERSION__: confirmed. 31 fixtures, 30 at 2.9.26 and 1 at 2.9.1, none with legacy-version.

Also: requirement, score and addon exports fail to import (exportData editor.svelte.ts:434 spreads an array into an object; importData parses with z.array). Not tested.

Not verified: behavior with real 2.0.x files; whether 2.0.x always saves private*IsOn; golden suite, svelte-check, builds; contents of the bundled viewer zips.
