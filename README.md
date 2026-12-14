# Make Your Interactive Choice Creator

Make Your Interactive Choice Creator (Make Your ICC) is a tool for making and playing interactive CYOAs. It is a fork of [ICC Plus 2](https://github.com/wahaha303/ICC-Plus-Svelte) by Wahaha303, maintained by PDV. The fork starts from ICC Plus 2 v2.11.4.

Releases are published at https://github.com/PDV-designer/Make-Your-ICC/releases.

## Repository layout

- `ICCPlus/` is the creator, a Svelte app built with Vite.
- `ICCPlus_Viewer/` is the standalone viewer that people host their CYOAs with.
- `desktop/` is the Electron desktop app.
- `scripts/` holds repository checks for the version and for leftover upstream branding.

## Upstream

The git remote `upstream` is `wahaha303/ICC-Plus-Svelte`. Upstream releases are read for ideas and fixes, but they are not merged into this repository. Changes from upstream are ported by hand when they are wanted.

## Version

The version is set in one place, the `version` field of the root `package.json`.

- The creator and viewer builds read it and show it as the app version.
- `desktop/package.json` keeps a copy because electron-builder and the auto-updater read it there. Run `npm run version:sync` after changing the root version. The desktop build fails if the two disagree.
- `npm run version:check -- vX.Y.Z` fails if the tag `vX.Y.Z` does not match the version. On GitHub Actions it reads the tag from `GITHUB_REF` when no tag is given. A release workflow should run it before building.

## Desktop app

The desktop app is named Make-Your-ICC (app ID `com.makeyouricc.app`). Its local server uses port 42017. ICC Plus 2 desktop uses port 42007, so both apps can run at the same time.

Because the name is different, the desktop app keeps its data in a different folder from ICC Plus 2. On its first start, if it has no saved data and an ICC Plus 2 desktop install with saved data is found, it offers once to import that data. The ICC Plus 2 data is copied and is not changed.

## Checks

Run these from the repository root. They need Node 22 and no installed packages.

- `npm test` runs the unit tests for the scripts and for the desktop import decision.
- `npm run check:branding` fails if upstream branding is left in the repository's files.
