# Make-Your-ICC desktop app

This folder is the Electron desktop app for Make Your Interactive Choice Creator. See the README at the repository root for an overview.

## Build

- Local Linux build: `npm run build:linux`
- Default release build: `npm run build`
- GitHub release publish from Linux CI: `npm run build:release:linux`

The build fails if the version in `package.json` here differs from the root `package.json`. Run `npm run version:sync` at the repository root to copy it over.

## Port

The local server uses port 42017. ICC Plus 2 desktop uses 42007.

## Import from ICC Plus 2

On the first start, the app checks whether it has any saved data and whether an ICC Plus 2 desktop data folder with saved data exists. If both are true, it offers to import the data once. The code is in `upstream-import/`. Set `MYICC_UPSTREAM_USERDATA` to a folder path to use a different ICC Plus 2 data folder, for example when testing.
