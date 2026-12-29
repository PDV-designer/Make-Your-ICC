# Version scheme 0.8.1 (issue 34)

## Goal

The fork uses its own version numbers, starting at 0.8.1. Files saved by the fork
carry "version": "0.8.1" and "legacy-version": "2.11.4". A file without
"legacy-version" is a legacy upstream project and is read by the 2.x rules. A
legacy file with no version is treated as 2.0.0. Files from before 2.0.0 are
unsupported, and code that exists only for them is removed.

This lands on its own branch after the rebrand PR and before the first release.
Whether upstream can load fork files is out of scope.

## Findings that change the work

1. The project loader never uses the file's version for the 2.10 and 2.11 checks.
   initializeApp passes tempApp.appVersion, but the field is tempApp.version.
   Nothing sets appVersion on a project, so the 1.18.9 default always applies and
   both migrations run on every load. Only importData in editor.svelte.ts passes
   the real version. Upstream main has the same code.
2. The 2.11 migration is not safe to repeat. For selFromRows, selFromGroups and
   selFromWhole it copies selNum into reqPoints and derives operator from
   selFromOperators. The 2.11 editor changes only reqPoints and operator, and new
   requirements are created with selNum 1 and selFromOperators '1'. A reload
   therefore resets the author's operator and value.
3. The 2.10 migration sets isNotRecalculateSelf whenever isNotRecalculatable is
   set. The 2.10 editor has separate checkboxes for them, so a reload turns the
   first one back on.
4. Upstream 2.11.0 and 2.11.1 set operator and cmpType but did not copy selNum
   into reqPoints. Version 2.11.2 copied it to the wrong object for nested
   requirements. Version 2.11.3 fixed that. Files saved by 2.11.0 to 2.11.2 can
   need the migration again.
5. AppSchema is z.looseObject in both stores, so unknown keys survive. The issue
   says they are stripped; that is not the case here.
6. initializeApp copies defaultApp into app and then copies the file over it. If
   defaultApp gains "legacy-version", a loaded 2.9.26 file leaves app holding
   version 2.9.26 plus a legacy-version. Saved that way, it would be misread as a
   fork file.

## Design

Add ICCPlus/src/lib/store/projectVersion.ts and an identical copy in
ICCPlus_Viewer/src/lib/store/. The single-package merge will remove the copy. The
module has no runtime imports, so Node can load it in the root test suite.

It exports:

- LEGACY_VERSION_KEY = 'legacy-version' and LEGACY_FORMAT_VERSION = '2.11.4'.
- ProjectVersion, a type with kind 'legacy' or 'fork', and version.
- compareVersion(a, b), with both arguments required and no defaults. Keep the
  existing beta suffix handling.
- resolveProjectVersion(data). If data has its own legacy-version key, the result
  is kind 'fork' with data.version. Otherwise it is kind 'legacy' with
  data.version, or 2.0.0 when the version is missing, empty or not a string.
- needsRequirementMigration(source): true for legacy versions below 2.11.3.
- needsRecalculateMigration(source): true for legacy versions below 2.10.0.
- stampProjectVersion(data, appVersion): sets both keys.
- migrateForkProject(data, source): an empty hook, called only for fork files.

Always resolve from the loaded file, never from app or defaultApp. The threshold
of 2.11.3 is a decision to confirm (see Open questions).

## Changes by file

### Version sources

- package.json: set version to 0.8.1.
- desktop/package.json: run npm run version:sync.
- desktop/package-lock.json: it still says iccplus_desktop 2.11.0. Correct its
  name and version. The sync script does not touch it; extending the script and
  the check to lockfiles is optional.
- scripts/check-version.mjs, scripts/sync-version.mjs, scripts/lib/version.cjs:
  no logic change is needed. They accept 0.8.1 already.
- The four Vite configs need no change. They inject the root version.

### Both stores (ICCPlus and ICCPlus_Viewer, src/lib/store/store.svelte.ts)

- app and defaultApp: add 'legacy-version' directly after version. Keep version
  as the first key, because ICCPlus_Viewer/add-comment.js finds the app literal
  by the text "{version".
- AppSchema: add optional version and 'legacy-version' strings. A strict string
  type would reject a file with a numeric version, so use a permissive type and
  let resolveProjectVersion handle bad values.
- Remove the local compareVersion and import the new one.
- migrateReq(req, source): take a ProjectVersion, with no default. Return early
  unless needsRequirementMigration(source) is true. The conversion is unchanged.
- initializeApp: resolve the source version at the top. Call migrateForkProject
  for fork files. Pass the source to every migrateReq call, and use
  needsRecalculateMigration for the two score checks.
- initializeApp: call stampProjectVersion(app, appVersion) right after the loop
  that copies tempApp into app. The data in memory is in the current format then.
- initStyling: remove the oldVersion parameter and the times-10 radius block.
- Remove the pre-2.0 branches listed below.
- types.ts in both packages: add 'legacy-version'?: string to App.

### Creator writers and importers

- editor.svelte.ts, exportData: write both keys.
- editor.svelte.ts, importData: call resolveProjectVersion on the data, delete
  both keys, and pass the source to the eight migrateReq calls (lines 597, 633,
  680, 783, 829, 933, 984 and 1000).
- editor.svelte.ts, autoSave: stamp the copy that is stored. Today it keeps the
  version of the file that was loaded.
- creator/AppSaveLoad.svelte: replace tempApp.version = appVersion with the stamp
  in imageSeparation, saveToDisk and saveApp (IndexedDB slots).
- creator/AppSaveLoad.svelte, exportWithViewer: stamp tempApp. Without separate
  images it does not set the version today.
- AppDesign, AppObjectSettings, AppRowSettings and Features/AppPrivateDesign:
  write both keys in the exported design file. Remove the oldVersion constant and
  the argument to initStyling. A design file with no version is now read as 2.0.0.

### Display and documentation

- App.svelte, both AppGlobalSettings.svelte files and the snackbar messages read
  appVersion and need no edit.
- InfoMain.svelte: change the fork changelog title from v2.11.4 to v0.8.1. State
  the new numbering and that files from before 2.0 are not supported.
- README.md: describe the two keys in the Version section. Keep the statement
  that the fork starts from ICC Plus 2 v2.11.4.

### Desktop

- upstream-import and js/idb-transfer.js need no change. They copy IndexedDB
  records as they are, so imported projects have no legacy-version and load as
  legacy. The version in idb-transfer.js is the database schema version.
- The db.version === 1 checks in both stores are also schema versions. Keep them.
- The viewer's build slots store selected ids, not projects. They have no version.
- desktop/web_viewer.zip, desktop/local_viewer.zip, the same zips under
  ICCPlus/public, and desktop/js/app.d3103a3b.js are old upstream builds. They
  show 2.11.4 and always run the old migrations. Rebuild them in the CI staging
  work before the first release.

## compareVersion and migrateReq calls

Line numbers are creator / viewer.

| Location | Class | Action |
| --- | --- | --- |
| compareVersion defaults, 10161 / 10141 | pre-2.0 | Remove the 1.18.9 default |
| migrateReq default, 10187 / 10167 | pre-2.0 | Remove the 1.18.9 default |
| migrateReq check for 2.11.0, 10243 / 10223 | 2.x | Keep for legacy, threshold 2.11.3 |
| Choice scores, 2.10.0, 10431 / 10421 | 2.x | Keep for legacy |
| Addon scores, 2.10.0, 10649 / 10647 | 2.x | Keep for legacy |
| migrateReq calls: 10352, 10494, 10562, 10640, 10771 / 10334, 10484, 10552, 10638, 10769 | 2.x | Pass the resolved source |
| Eight migrateReq calls in importData (creator only) | 2.x | Pass the resolved source |

## Migration branches

"First seen" is the first commit in this history that contains the conversion.
History for the 2.x code starts at 2.0.0-beta-0.9.3.

### Pre-2.0 only: remove

| Branch | Evidence |
| --- | --- |
| initStyling times-10 radius, and all checks for a missing version or 2.0.0-beta | Runs only for those two cases; release 2.0.0 writes "2.0.0" |
| isNotShownObjects and isNotShownPointBar defaults on point types | Runs only when version is missing |
| Object to id: rowDesignGroups, objectDesignGroups, choice groups | Types are string[] in 2.0.0 |
| Object to id: design group elements and backpackElements, group elements and rowElements | Types are string[] in 2.0.0 |
| hexa colors in initStyling and point types | Types are string in 2.0.0 |
| pointTypeToMultiply, pointTypeToDivide and startingSumAt* scalar to array | Arrays in 2.0.0 |
| Choice fadeTransitionTime split into in and out times | The 2.0.0 editor writes the split fields |
| Missing group elements and rowElements; missing design group activatedId, elements and backpackElements | Required in the 2.0.0 types |
| Addon template missing or 0 | The 2.0.0 creation code I found writes 1 |
| Point type initValue missing (two places) | Required in the 2.0.0 types |

### 2.x: keep under the legacy path

| Branch | First seen |
| --- | --- |
| orRequired to orRequireds, all copies | 2.8.0; earlier 2.x saves orRequired only |
| Missing word replaceText | 2.1.0 |
| Multi-choice styling defaults (isMain) | 2.1.0 |
| Remove defaultAspectWidth and defaultAspectHeight | 2.3.0; 2.0.0 writes them |
| initMultipleTimesMinus | 2.3.1 |
| useTextEditor default (creator) | 2.4.3 |
| String width and boolean defaultWidth cleanup | 2.6.3 |
| Design group groupElements default | 2.8.0 |
| useAddonDesign and useAddonImage defaults | 2.8.1 |
| sfxId split | 2.9.2 |
| addonJustify default | 2.9.24 |

### Applies to both: keep for every file

- keysToRemove, index and parentId assignment, and duplicate id checks.
- Default empty requireds arrays.
- initFilterStyling defaults, and removal of styling when isPrivateStyling is off.

The kept 2.x branches check the shape of the data and do nothing to current data.
Leave them ungated in this change. Moving them behind the legacy check is a later
cleanup.

### Unsure

- private*IsOn inference in initPrivateStyling. It was present in the betas and
  the 2.0.0 editor uses the flags, so it is probably pre-2.0 only. A wrong removal
  would silently drop private styling. Keep it unless 2.0.x samples show that the
  flags are always saved.
- idOfAllowChoice string to array. The type is string[] in 2.0.0, but the
  conversion was added in 2.1.2. It is probably a late fix for 1.x files. It is
  safe to keep.
- getOldAutoSave and setOldSave in editor.svelte.ts. They read a database named
  ICCPlus and then delete it. They were present in the betas, so they probably
  serve 1.x. They delete user data, so handle them in a separate issue.
- The addon template and fadeTransitionTime rows above rest on the 2.0.0 editor
  code. Test them with a real 2.0.x file before removal.

## Tests to write first

### Root npm test

scripts/test/project-version.test.mjs imports both copies of projectVersion.ts.
Node 22.18 or later loads TypeScript without a flag. State that minimum in the
README. Cases:

1. A file with legacy-version is 'fork' and keeps its own version.
2. A file without it is 'legacy' and keeps its version.
3. A legacy file with a missing, empty or non-string version resolves to 2.0.0.
4. Version 0.8.1 without legacy-version is still 'legacy'.
5. needsRequirementMigration is true for legacy 2.0.0, 2.9.26 and 2.11.2, and
   false for legacy 2.11.3 and 2.11.4 and for fork 0.8.1.
6. needsRecalculateMigration is true for legacy 2.9.29, and false for legacy
   2.10.0 and for fork 0.8.1.
7. compareVersion orders 2.9.26 before 2.10.0, and 0.8.1 before 0.10.0.
8. stampProjectVersion replaces an old version and sets both keys.
9. The creator and viewer copies of the module are identical.
10. Neither store contains 1.18.9, 2.0.0-beta or tempApp.appVersion.
11. The root version is not 2.x, so an accidental return to the old scheme fails.

version.test.mjs uses 2.11.4 as sample data and still passes. Add one case for
0.8.1. build-version.test.js reads the desktop version and needs no change. Add a
case to desktop/test that the package versions agree in the repository itself.

### Store tests through Vite

These need installed packages, so they belong beside the golden suite and can
reuse openStore from tests/golden/lib.mjs:

1. A 2.9.x file with a selFromRows requirement migrates.
2. A fork file with an edited operator and reqPoints is unchanged by a load.
3. Loading, serializing and loading again gives the same requirements.
4. After loading a 2.9.26 file, app has version 0.8.1 and legacy-version 2.11.4.
5. A 2.10 or later file keeps isNotRecalculateSelf off when it was saved off.
6. A 2.0 to 2.7 file with only orRequired gets orRequireds.

### Manual or end-to-end checks

Check both keys in a saved JSON file, a zip, a viewer export with and without
separate images, an IndexedDB slot, an autosave, a row export and a design export.
Run svelte-check in both packages.

## Golden suite (branch t0.3-reference-capture)

- It records points, choices and activated ids. It does not assert versions.
- All 31 fixtures are version 2.9.1 or 2.9.26 and have no legacy-version. They
  need both migrations before and after this change, so no golden should change. Do
  not run it with --update for this work; a difference is a bug.
- A scan of the fixtures for most of the removed shapes found none.
- openStore uses configFile: false and defines no __APP_VERSION__. The stores
  read that name at import, so the suite will throw once it is combined with the
  rebrand branch. Add a define for it in tests/golden/lib.mjs. The branch that
  merges second should carry the fix.
- Add at least one fork-format fixture and one 2.11.x fixture.

## Order of work

1. Add the failing root tests.
2. Add projectVersion.ts to both packages.
3. Wire both stores and importData, including the stamp in initializeApp.
4. Update every writer.
5. Remove the pre-2.0 branches in a separate commit, so it can be reverted alone.
6. Set 0.8.1 and sync. Update the changelog and README.
7. Run npm test, svelte-check, both builds and the golden suite.

Steps 3 and 4 must land together. Changing the number without them would write
0.8.1 files that lack legacy-version.

## Risks

- Correcting the version argument changes how 2.10 and later legacy files load.
  They keep the author's saved values, while upstream resets them.
- A legacy file saved by autosave or viewer export can hold migrated data under
  an old version number. It will be migrated again. Upstream does this too, and
  such files cannot be identified.
- Removing a branch that a 2.x file still needs would lose data without an error.
- Dev desktop builds at 2.11.4 will not update to 0.8.1, because it is lower. No
  fork release exists, so tell testers to reinstall.
- The release upstream-v2.11.4 is marked Latest and the updater reads this
  repository's releases. Mark it as a prerelease, or confirm that v0.8.1 becomes
  Latest.

## Open questions

1. Should legacy checks use the file's real version, with the requirement
   threshold at 2.11.3? Recommended: yes. The alternative is to copy upstream and
   migrate every legacy file, which keeps resetting edited requirements.
2. Should pre-2.0 files be rejected with a message? They now load with wrong
   styling or broken references. The issue asks for no handling, so this plan adds
   none.
3. Should a fork file newer than the app show a warning? Not in this change.
4. Requirement, score and addon exports appear not to import. exportData spreads
   the array into an object, but importData expects an array. This comes from
   reading the code, not from a test. Recommended: a separate issue.
