// Fails when the version in the root package.json disagrees with the git tag
// being built, or with a package.json that keeps its own copy of the version.
//
// Usage:
//   node scripts/check-version.mjs [vX.Y.Z]
// Without an argument, the tag is taken from GITHUB_REF when it is a tag ref
// (refs/tags/...), so a GitHub Actions release job can run it with no
// arguments. When there is no tag, only the package versions are checked.
import { checkTag, checkPackageVersions, readRootVersion, readSyncedPackages } from './lib/version.cjs';

function tagFromEnvironment() {
    const ref = process.env.GITHUB_REF || '';
    return ref.startsWith('refs/tags/') ? ref : null;
}

const tag = process.argv[2] || tagFromEnvironment();
const version = readRootVersion();
const problems = checkPackageVersions(version, readSyncedPackages());

if (tag) {
    const result = checkTag(tag, version);
    if (result.ok) {
        console.log(result.message);
    } else {
        problems.push(result.message);
    }
} else {
    console.log('No tag given; checking package versions only.');
}

if (problems.length > 0) {
    for (const problem of problems) console.error(problem);
    process.exit(1);
}
console.log(`Version ${version} is consistent.`);
