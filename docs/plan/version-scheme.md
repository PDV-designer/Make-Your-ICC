# Version scheme 0.8.1 (issue 34)

## Goal

The fork uses its own version numbers, starting at 0.8.1. Files saved by the fork carry
"version": "0.8.1" and "legacy-version": "2.11.4". A file without "legacy-version" is a legacy
upstream project and is read by the 2.x rules. A legacy file with no version is treated as
2.0.0. Files from before 2.0.0 are unsupported, and code that exists only for them is removed.

This lands on its own branch after the rebrand PR and before the first release. Whether upstream
can load fork files is out of scope.

## Prerequisites and release gate

| Item | Needed before |
| --- | --- |
| Rebrand branch t0.6-rebrand (this branch already contains it) | Merging this branch |
| Golden suite branch t0.3-reference-capture merged with this branch, plus a define for `__APP_VERSION__` in openStore (tests/golden/lib.mjs) | The store tests and the golden replay |
| Issue 29: the loader does not convert requirements on addon scores. It lands first, in its own PR, with its own golden update | Stamping loaded projects as fork files |
| Issue 6 (one build produces both viewer zips) and issue 8 (CI stages desktop assets) | Shipping any build that contains the new writers |

The last row is a dependency on other work, not part of this branch. This branch may merge to
main before issues 6 and 8 are done, but no release, Pages deploy or desktop artifact may be
published until both have landed. The reason is that exportWithViewer (AppSaveLoad.svelte:532)
puts the project into the checked-in web_viewer.zip or local_viewer.zip. Both zips, and
desktop/js/app.d3103a3b.js, contain the old loader, which ignores the version and migrates every
file. An export with correct keys would still have its edited requirements reset when opened.

Issue 8 gains two acceptance checks: no staged bundle contains the string "1.18.9", which is
present in every old bundle, and the export test under "End-to-end checks" passes.

## Findings that change the work

1. The project loader never uses the file's version for the 2.10 and 2.11 checks. initializeApp
   passes tempApp.appVersion, but the field is tempApp.version. The 1.18.9 default always applies
   and both migrations run on every load. Only importData passes the file's version.
2. Repeating the 2.11 migration loses edits. It copies selNum into reqPoints and derives operator
   from selFromOperators. The 2.11 editor changes only reqPoints and operator, and creates
   requirements with selNum 1 and selFromOperators '1'. The migration also resets each operand in
   `more` that has type 'id' to a point type, although 2.11 uses 'id' for choices, rows and groups.
3. The 2.10 migration sets isNotRecalculateSelf whenever isNotRecalculatable is set. The 2.10
   editor has a checkbox for each, so a reload turns the first one back on.
4. Version 2.11.0 introduced cmpType. No earlier version writes it. Every 2.11 migration sets it on
   each comparison requirement, and the 2.11 editor sets it on creation. Its presence therefore
   shows whether a requirement has been converted, whatever version number the file carries.
5. Versions 2.11.0 and 2.11.1 set operator but left reqPoints at its old value, which is 0.
   Version 2.11.2 copied selNum for the outermost requirement only. For a nested one it
   overwrote reqPoints on the outermost requirement instead. Version 2.11.3 fixed this.
6. Upstream never converts some requirements: those on selectable-addon scores, those in the
   clipboard arrays, and addon requirements in a .choice import. In that import the loop at
   editor.svelte.ts:826-830 reads clone.requireds[j] where it should read addon.requireds[j].
7. importData never applies the 2.10 score conversion. Today the next project load applies it.
   Once projects are saved as fork files, nothing would.
8. Upstream wrote no version into row, choice, addon, score and requirement exports before 2.11.0.
   From 2.11.0, addon, score and requirement exports are objects with numeric keys, and the
   importers, which require arrays, reject them.
9. initializeApp copies defaultApp into app and then copies the file over it. If defaultApp gains
   "legacy-version", a loaded 2.9.26 file leaves app with version 2.9.26 and a legacy-version.

## Design

Add ICCPlus/src/lib/store/projectVersion.ts and an identical copy in ICCPlus_Viewer. The
single-package merge will remove the copy. The module has no runtime imports, so Node can load it
in the root tests. It exports:

- LEGACY_VERSION_KEY = 'legacy-version' and LEGACY_FORMAT_VERSION = '2.11.4'.
- ProjectVersion, a type with kind 'legacy' or 'fork', and version.
- compareVersion(a, b), with both arguments required. Any suffix that starts with "-beta" counts
  as a beta. The current code reads "2.0.0-beta-0.9.3" as higher than 2.0.0.
- resolveProjectVersion(data), described below.
- isUnsupportedVersion(source): true for a legacy version below 2.0.0, including 2.0.0 betas.
- needsSelNumRepair(source): true for legacy versions below 2.11.3.
- needsRecalculateMigration(source): true for legacy versions below 2.10.0.
- stampProjectVersion(data, appVersion): sets both keys.
- migrateForkProject(data, source): an empty function, called only for fork files.

### resolveProjectVersion

- The file is kind 'fork' when legacy-version is a non-empty string. No other field is consulted.
- Otherwise it is kind 'legacy' with data.version, or 2.0.0 when the version is missing, null,
  empty, not a string, or does not start with two numbers separated by a dot.
- It must handle null itself. The viewer passes both project.json (App.svelte:228) and the embedded
  project (App.svelte:185 and 235) to initializeApp without removeNulls or AppSchema.

The source is resolved from the data passed to initializeApp, never from app or defaultApp
separately. The one exception is the viewer's embedded project. When project.json is missing, the
viewer passes a copy of app. That works because the export replaces the whole app literal in the
bundle: a fork export has both keys, and a legacy project pasted into the literal has no
legacy-version. A test covers both cases.

### Legacy files with a version below 2.0.0

A file that states a version such as 1.9.0, 2.0.0-beta or 2.0.0-beta-0.9.3 is legacy and
unsupported. It keeps its stated version for comparisons, so it gets the same 2.x conversions as a
2.0.0 file and none of the removed pre-2.0 conversions. The times-10 radius scaling for betas is
removed. The result is not tested or guaranteed. Whether to refuse these files is question 4.
Legacy files at 2.12.0 or later get no extra handling.

### Requirement conversion

migrateReq(req, source) returns at once for fork files. For any legacy file it walks the
requirement, its orRequireds and its nested requireds, and handles each one by its own state.

If cmpType is absent, the requirement was never converted. Apply the 2.11.4 conversion unchanged.
This applies at every legacy version, because of finding 6.

If cmpType is present, the requirement was converted or created by 2.11.x. The rules per field are:

| Field | Rule when old and new fields disagree | Reason |
| --- | --- | --- |
| operator | Keep it if it is '1' to '6'. Otherwise derive it from selFromOperators | Every 2.11.x version set it correctly on load, so a difference is an edit |
| cmpType | Keep | Set by the migration or chosen on creation |
| more[].cmpType | Keep. Derive it from more[].type only when absent | Finding 2 |
| reqPoints, not 0 | Keep | The old default is 0, so another value came from an edit or an earlier copy of selNum |
| reqPoints, 0 or missing | Use the repair rule below | A 0 can be an edit or the missing copy |
| selNum, selFromOperators | Leave as they are | Only used as evidence |

The repair rule applies to the three selFrom types, when needsSelNumRepair is true, cmpType is
NUMBER and selNum is not 0:

1. In a file that states 2.11.2, keep 0 on an outermost requirement. That version had already
   copied selNum there on load, so 0 is an edit.
2. If selNum is not 1 or selFromOperators is not '1', the requirement predates 2.11, because 2.11
   always creates it with those values. Copy selNum. Question 3 covers the uncertain part.
3. If both have those values and operator is '2', copy selNum. This is the converted form of an old
   "at least 1". A new "at least 0" looks the same, but it is always true and has no use.
4. Otherwise keep 0. It is a requirement created in 2.11, such as "more than 0" or "equal to 0".

Three cases cannot be distinguished or recovered from the file:

- An old requirement whose operator was edited in 2.11.0 or 2.11.1 while the value stayed 0. The
  author may have accepted the 0 or not noticed it. This is question 3. If its old fields were 1
  and '1', it also looks the same as a new requirement, and rule 4 keeps the 0.
- A points requirement whose reqPoints was overwritten by 2.11.2 because it contains a nested
  selFrom requirement. The original value is gone. Leave the file's value.
- An edit that upstream had already reset on a reload before the file was saved.

### Score conversion
migrateScore(score, source) sets isNotRecalculateSelf when isNotRecalculatable is set and
needsRecalculateMigration is true, and calls migrateReq on the score's requirements.

An export with no version resolves to 2.0.0 and gets this conversion. A 2.10 export has no version
either, so an unchecked "Not Recalculated by This Choice" box in it is turned on. The two cannot be
told apart, and upstream gives the same result after a reload.

## Changes by file

### Version sources
- package.json: set version to 0.8.1. desktop/package.json: run npm run version:sync.
- desktop/package-lock.json still says iccplus_desktop 2.11.0. Correct its name and version. The
  sync script does not change it, and extending the script is not part of this work.
- The version scripts and the four Vite configs need no change.

### Both stores (ICCPlus and ICCPlus_Viewer, src/lib/store/store.svelte.ts)

- app and defaultApp: add 'legacy-version' directly after version. Keep version as the first key,
  because ICCPlus_Viewer/add-comment.js finds the app literal by the text "{version".
- AppSchema is z.looseObject, so unknown keys already survive. Add both keys with a permissive type,
  so that a numeric version does not reject the file. types.ts: add 'legacy-version'?: string to App.
- Remove the local compareVersion and import the new one.
- Replace migrateReq with the rules above and add migrateScore. Add migrateAddon, migrateChoice and
  migrateRow, which call them for every requirement and score they contain.
- initializeApp: resolve the source first and call migrateForkProject for fork files. Pass the
  source to every migrateReq call and use migrateScore for choice and addon scores.
- initializeApp: convert the clipboard arrays with the project's source: tmpRequired, tmpScore,
  tmpAddon, tmpChoice and tmpRow. All five hold copies of project data that can be pasted later.
  Apply the same orRequired to orRequireds conversion to them.
- initializeApp: call stampProjectVersion(app, appVersion) after the loop that copies tempApp into
  app. The data in memory is in the current format then.
- initStyling: remove the oldVersion parameter and the times-10 radius block.

### Creator importers
- editor.svelte.ts, importData: resolve the source, delete both keys, and call the matching
  migrate function on the parsed data before it is inserted into app. This replaces the eight
  migrateReq calls (lines 597, 633, 680, 783, 829, 933, 984 and 1000), adds the score conversion,
  covers selectable-addon score requirements, and removes the bug at line 828.

### Requirement, score and addon exports

Decision: write a versioned envelope in this branch. The alternative was to defer the three formats
and stamp only row and choice exports. The envelope is recommended because the first release fixes
the file format, a bare array has no place for a version, and the present output cannot be imported
at all. The cost is one new shape and one reader function.

- exportData writes { version, legacy-version, type, items } for the three array formats. Row and
  choice exports stay flat objects with both keys.
- The importers read items from any of these shapes before the array schema check:
  1. The envelope.
  2. A bare array, written by upstream before 2.11.0. It has no version and resolves to 2.0.0.
  3. An object with numeric keys and a version, written by upstream 2.11.x.

### Creator writers
- editor.svelte.ts, autoSave: stamp the stored copy. Today it keeps the loaded file's version.
- AppSaveLoad.svelte: replace tempApp.version = appVersion with the stamp in imageSeparation (line
  213), saveToDisk (706) and saveApp (731). Stamp tempApp in exportWithViewer, which does not set
  the version when separate images are off.
- AppDesign, AppObjectSettings, AppRowSettings and Features/AppPrivateDesign: write both keys in
  the exported design file. Remove oldVersion and the branch for files with no styling key. A file
  without one now fails with the existing load error message.

### Display, documentation and desktop

- InfoMain.svelte: change the fork changelog title to v0.8.1. State the new numbering and that files
  from before 2.0 are not supported.
- README.md: describe the two keys, and state Node 22.18 as the minimum for the root tests.
- upstream-import, js/idb-transfer.js and the db.version === 1 checks need no change. Those are
  database schema versions, and imported projects have no legacy-version, so they load as legacy.

## Version checks and calls to change

Line numbers are creator / viewer.

| Location | Action |
| --- | --- |
| Defaults in compareVersion, 10161 / 10141, and migrateReq, 10187 / 10167 | Remove 1.18.9 |
| migrateReq check for 2.11.0, 10243 / 10223 | Replace with the per-requirement rules |
| Choice scores, 10431 / 10421, and addon scores, 10649 / 10647 | Use migrateScore |
| migrateReq calls: 10352, 10494, 10562, 10640, 10771 / 10334, 10484, 10552, 10638, 10769 | Pass the resolved source |

## Migration branches

"First seen" is the first commit in this history that contains the conversion.

### Pre-2.0 only: remove

| Branch | Evidence |
| --- | --- |
| initStyling times-10 radius, and all checks for a missing version or 2.0.0-beta | Release 2.0.0 writes "2.0.0" |
| Design importers that accept a file with no styling key: AppDesign.svelte:165, AppRowSettings.svelte:259, AppObjectSettings.svelte:203, Features/AppPrivateDesign.svelte:143 | 2.0.0 exports version and styling in all four |
| isNotShownObjects and isNotShownPointBar defaults on point types | Runs only when version is missing |
| Object to id: rowDesignGroups, objectDesignGroups, choice groups, design group elements and backpackElements, group elements and rowElements | Types are string[] in 2.0.0 |
| hexa colors in initStyling and point types | Types are string in 2.0.0 |
| pointTypeToMultiply, pointTypeToDivide and startingSumAt* scalar to array | Arrays in 2.0.0 |
| Choice fadeTransitionTime split into in and out times | It needs fadeTransitionIsOn on the choice, which no 2.0.0 code sets |
| Missing group elements and rowElements; missing design group activatedId, elements and backpackElements | Required in the 2.0.0 types |
| Addon template missing or 0 | The 2.0.0 creation code writes 1 |

The fadeTransitionTime and template rows rest on reading the 2.0.0 source. Check them with a file
saved by a 2.0.x build before removal. If none can be made, keep those two branches.

### 2.x: keep

| Branch | First seen |
| --- | --- |
| orRequired to orRequireds, all copies; design group groupElements default | 2.8.0 |
| Missing word replaceText | 2.8.8 (commit 14cbafd) |
| Multi-choice styling defaults (isMain) | 2.1.0 |
| Remove defaultAspectWidth and defaultAspectHeight | 2.3.0 |
| initMultipleTimesMinus | 2.3.1 |
| useTextEditor default (creator) | 2.4.3 |
| String width and boolean defaultWidth cleanup | 2.6.3 |
| useAddonDesign and useAddonImage defaults | 2.8.1 |
| sfxId split | 2.9.2 |
| addonJustify default | 2.9.24 |

These branches check the shape of the data and do nothing to current data. They stay ungated, so
they also run on fork files.

### Keep for every file
- keysToRemove, index and parentId assignment, duplicate id checks, default empty requireds.
- initFilterStyling defaults, and removal of styling when isPrivateStyling is off.
- The point type initValue fallback. removeNulls can drop a null value, and the check is one line.
- private*IsOn inference and idOfAllowChoice string to array. They are probably pre-2.0 only, but a
  wrong removal would lose private styling or allowed choices.
- getOldAutoSave and setOldSave. They delete a user database, so they need a separate issue.

## Tests to write first

### Root npm test: scripts/test/project-version.test.mjs
1. resolveProjectVersion: a file with legacy-version is 'fork'. One without it is 'legacy', also at
   version 0.8.1. A null legacy-version is 'legacy'.
2. A missing, null, empty, numeric or unreadable legacy version resolves to 2.0.0.
3. isUnsupportedVersion is true for 1.9.0, 2.0.0-beta and 2.0.0-beta-0.9.3, and false for 2.0.0, a
   missing version and fork 0.8.1.
4. needsSelNumRepair is true for 2.0.0 and 2.11.2, and false for 2.11.3 and fork 0.8.1.
   needsRecalculateMigration is true for 2.9.29, and false for 2.10.0 and fork 0.8.1.
5. compareVersion orders 2.9.26 before 2.10.0. stampProjectVersion replaces an old version.
6. Both copies of the module are identical, and neither store contains 1.18.9 or tempApp.appVersion.
7. The root version is not 2.x, and the package versions in the repository agree.

### Store tests through Vite

These are new files beside the golden suite that use openStore and assert values directly.
1. Each row of the field table and each repair rule, at the outermost level and nested. Include an
   unrepaired 2.11.0 requirement, an edited 2.11.1 one that must survive, and a nested 2.11.2 one.
2. A 2.9.x requirement gives the same result as the 2.11.4 conversion.
3. A 2.11.4 file with an unconverted requirement on an addon score is converted.
4. A fork file is unchanged by load, serialize and load. A legacy file is unchanged by a second load.
5. Import, save, reopen: import an unversioned .row whose choice and selectable addon have scores
   with isNotRecalculatable and selFrom requirements. Serialize, load, and check the flags, the
   requirements and the point totals after selecting the choice.
6. The same for .choice (with addon requirements), .addon, .score and .req, in every accepted shape.
7. A legacy project with filled clipboard arrays: load, save, reopen, paste, and check the result.
8. After loading a 2.9.26 file, app has version 0.8.1 and legacy-version 2.11.4.
9. Viewer embedded project: a stamped app copy is not converted, and a legacy one is, with nulls.

### Golden suite
- Replay the existing goldens unchanged and never with --update on this branch. All 31 fixtures are
  version 2.9.1 or 2.9.26, so they need both conversions before and after this change.
- Two fixtures, fixture-freelabel and fixture-msprice, have selFrom requirements on addon scores.
  Their goldens record the upstream bug in issue 29 and may change when it is fixed. That update
  belongs to the PR for issue 29, which is why it lands first.

### End-to-end checks
- Check both keys in a saved JSON file, a zip, an IndexedDB slot, an autosave and every export type.
- With rebuilt zips, open a web and a local viewer export, each with and without separate images. An
  edited requirement and an unchecked isNotRecalculateSelf must survive.

## Order of work

1. Merge the golden suite branch and the issue 29 fix. Add the `__APP_VERSION__` define.
2. Add the failing tests, then projectVersion.ts in both packages.
3. Wire both stores, importData and every writer, and set 0.8.1. These land together, because a
   partial change would write 0.8.1 files without legacy-version or skip conversions.
4. Remove the pre-2.0 branches in a separate commit, so it can be reverted alone.
5. Update the changelog and README. Run all tests, svelte-check, both builds and the golden replay.

## Risks and accepted limits

- 2.10 and later legacy files keep the author's saved values, while upstream resets them.
- A legacy autosave or viewer export can carry an older version number than its data. The cmpType
  check protects its requirements, except for a deliberate 0. Its score flags are converted again.
- A 2.10 or 2.11 project saved right after importing an older fragment can hold an unconverted
  score flag. It cannot be told from an unchecked box, so it is left as it is.
- A fork file newer than the app loads without a warning. Dev desktop builds at 2.11.4 will not
  update to 0.8.1, so testers reinstall.

## Open questions for Jacob

1. Should legacy files be converted according to their own saved version, or on every load as
   upstream does? Recommendation: use the saved version. Tradeoff: authors keep their edits, but
   some 2.10 and later projects will behave differently here than in upstream.
2. Should the repair of zero values cover files from 2.11.0 to 2.11.2 (threshold 2.11.3), or stop at
   2.11.0? Recommendation: 2.11.3. Tradeoff: 2.11.3 can replace a 0 that an author wanted, while
   2.11.0 leaves an unrepaired "at least 3" as "at least 0", which always passes; upstream committed
   these versions within 40 hours, so few files are likely.
3. If the threshold is 2.11.3, what should happen to an old requirement whose operator was edited in
   those versions while the value stayed 0? Recommendation: keep the operator and restore the old
   number, because the bug put the 0 there. Tradeoff: an author who saw the 0 and wanted it loses it.
4. Should pre-2.0 files get a message? Recommendation: refuse a file that states a version below
   2.0.0, and show a warning when a file has no version, because the old loader treats a missing
   version as pre-2.0. Tradeoff: this adds a little code for unsupported files, but without it
   they load with wrong styling or broken references and no explanation.
5. Should the upstream-v2.11.4 release on GitHub be marked as a prerelease? It is marked Latest, and
   the desktop updater reads this repository's releases. Recommendation: yes. Tradeoff: it is a
   public change to the release page, but it stops the updater from treating 2.11.4 as our latest.
