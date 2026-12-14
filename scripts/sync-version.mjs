// Copies the version from the root package.json into each package.json that
// keeps its own copy (currently desktop/package.json, which electron-builder
// and electron-updater read). The file's indentation is preserved.
import fs from 'node:fs';
import path from 'node:path';
import { SYNCED_PACKAGES, readRootVersion, defaultRoot } from './lib/version.cjs';

const root = defaultRoot();
const version = readRootVersion(root);

for (const file of SYNCED_PACKAGES) {
    const fullPath = path.join(root, file);
    const text = fs.readFileSync(fullPath, 'utf-8');
    const indent = text.match(/^[ \t]+(?=")/m)?.[0] ?? '\t';
    const data = JSON.parse(text);
    if (data.version === version) {
        console.log(`${file} already has version ${version}.`);
        continue;
    }
    data.version = version;
    fs.writeFileSync(fullPath, JSON.stringify(data, null, indent) + (text.endsWith('\n') ? '\n' : ''));
    console.log(`${file}: version set to ${version}.`);
}
