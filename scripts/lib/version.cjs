// Helpers for the single version source. The root package.json holds the
// version; everything else reads it or is checked against it.
// This file is CommonJS so that desktop/build.js (CommonJS) can require it.
'use strict';

const fs = require('fs');
const path = require('path');

const VERSION_PATTERN = /^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$/;

// package.json files that carry their own copy of the version and must agree
// with the root. The creator and viewer packages read the root version through
// Vite and have no version field of their own.
const SYNCED_PACKAGES = ['desktop/package.json'];

function isValidVersion(version) {
    return typeof version === 'string' && VERSION_PATTERN.test(version);
}

function tagToVersion(tag) {
    const name = String(tag).replace(/^refs\/tags\//, '');
    if (!name.startsWith('v')) return null;
    const version = name.slice(1);
    return isValidVersion(version) ? version : null;
}

function checkTag(tag, version) {
    const tagVersion = tagToVersion(tag);
    if (tagVersion === null) {
        return { ok: false, message: `Tag ${tag} is not of the form vX.Y.Z.` };
    }
    if (tagVersion !== version) {
        return {
            ok: false,
            message: `Tag ${tag} does not match version ${version} in the root package.json. Change the version or the tag so they agree.`,
        };
    }
    return { ok: true, message: `Tag ${tag} matches version ${version}.` };
}

function checkPackageVersions(rootVersion, packages) {
    return packages
        .filter((pkg) => pkg.version !== rootVersion)
        .map((pkg) => `${pkg.file} has version ${pkg.version}, but the root package.json has ${rootVersion}. Run "npm run version:sync" at the repository root.`);
}

function readVersion(packageJsonPath) {
    const version = JSON.parse(fs.readFileSync(packageJsonPath, 'utf-8')).version;
    if (!isValidVersion(version)) {
        throw new Error(`${packageJsonPath}: "${version}" is not a valid version.`);
    }
    return version;
}

function defaultRoot() {
    return process.env.MYICC_ROOT || path.resolve(__dirname, '..', '..');
}

function readRootVersion(root = defaultRoot()) {
    return readVersion(path.join(root, 'package.json'));
}

function readSyncedPackages(root = defaultRoot()) {
    return SYNCED_PACKAGES.map((file) => ({
        file,
        version: JSON.parse(fs.readFileSync(path.join(root, file), 'utf-8')).version,
    }));
}

module.exports = {
    SYNCED_PACKAGES,
    isValidVersion,
    tagToVersion,
    checkTag,
    checkPackageVersions,
    readVersion,
    readRootVersion,
    readSyncedPackages,
    defaultRoot,
};
