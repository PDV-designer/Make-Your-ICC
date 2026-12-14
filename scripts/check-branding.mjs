// Fails when upstream ICC Plus branding is left in the repository's files.
//
// Usage: node scripts/check-branding.mjs   (or: npm run check:branding)
//
// It scans every file git knows about (tracked, plus untracked files that are
// not ignored), skipping binary files, lockfiles and third-party license
// lists. Matches in ALLOWED are expected: the license notice, upstream's
// changelog history, the README's description of the upstream remote, and the
// desktop code that imports data from an upstream ICC Plus 2 install.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const RULES = [
    // Case-sensitive on purpose: it matches the acceptance test in issue #7
    // (`grep -r wahaha303`), so the credit line "by Wahaha303" is allowed.
    { id: 'wahaha303', pattern: /wahaha303/ },
    { id: 'hikawasisters', pattern: /hikawasisters/i },
    { id: 'ko-fi', pattern: /ko-fi\.com/i },
    { id: 'icc-plus-name', pattern: /ICC Plus/i },
    // Case-sensitive, so the folder name ICCPlus_Viewer/ is not matched.
    { id: 'icc-plus-desktop', pattern: /ICCPlus-Desktop|com\.iccplus\.app|iccplus_desktop|iccplus_viewer|"name": "iccplus"/ },
    { id: 'cyoa-plus', pattern: /CYOA Plus/i },
    { id: 'creator-plus', pattern: /Creator Plus/i },
];

export const ALLOWED = [
    { path: /^(desktop\/)?LICENSE$/, rules: ['wahaha303'], reason: 'MIT copyright notice of the original author.' },
    { path: /^ICCPlus\/src\/App\.svelte$/, rules: ['ko-fi'], line: /ko-fi\.com\/\.\.\./, reason: 'The Ko-fi button is kept as a comment with a placeholder address.' },
    { path: /^README\.md$/, rules: ['wahaha303', 'icc-plus-name'], reason: 'The README names the upstream project and remote.' },
    { path: /^ICCPlus\/src\/lib\/information\/InfoMain\.svelte$/, rules: ['icc-plus-name'], reason: 'Upstream changelog history and the fork entry that names it.' },
    { path: /^desktop\/(upstream-import\/|test\/upstream-import\.test\.js$|README\.md$)/, rules: ['icc-plus-name'], reason: 'Imports data from an installed ICC Plus 2 desktop app, so it names that app.' },
    { path: /^package\.json$/, rules: ['icc-plus-name'], line: /"description"/, reason: 'The description says what the fork is a fork of.' },
    { path: /^scripts\/(check-branding\.mjs|test\/check-branding\.test\.mjs)$/, rules: RULES.map((r) => r.id), reason: 'This checker and its tests contain the patterns.' },
];

// desktop/index.html and desktop/js/ (except the hand-written files below)
// are upstream's committed build output of the creator. They stay stale until
// issue #8 removes them and builds them in CI, so they are not checked.
const STALE_BUILD_OUTPUT = /^desktop\/(index\.html|js\/(app|chunk-vendors|rolldown-runtime)\.[0-9a-f]+\.js)$/;
const SKIPPED_PATH = /(^|\/)(node_modules|dist)\/|(^|\/)package-lock\.json$|(^|\/)third-party-licenses\.json$/;
const BINARY_EXTENSION = /\.(zip|png|jpe?g|gif|ico|icns|webp|woff2?|ttf|otf|eot|mp3|ogg|wav|pdf)$/i;

export function findViolations(files, rules, allowed) {
    const violations = [];
    for (const file of files) {
        const lines = file.text.split('\n');
        lines.forEach((lineText, index) => {
            for (const rule of rules) {
                if (!rule.pattern.test(lineText)) continue;
                const isAllowed = allowed.some((entry) =>
                    entry.path.test(file.path) &&
                    entry.rules.includes(rule.id) &&
                    (!entry.line || entry.line.test(lineText)));
                if (!isAllowed) {
                    violations.push({ file: file.path, line: index + 1, rule: rule.id, text: lineText.trim().slice(0, 160) });
                }
            }
        });
    }
    return violations;
}

function listRepositoryFiles(root) {
    const output = execFileSync('git', ['ls-files', '--cached', '--others', '--exclude-standard', '-z'], { cwd: root, encoding: 'utf-8' });
    return output.split('\0').filter((file) =>
        file && !SKIPPED_PATH.test(file) && !STALE_BUILD_OUTPUT.test(file) && !BINARY_EXTENSION.test(file) && fs.existsSync(path.join(root, file)));
}

function main() {
    const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
    const files = listRepositoryFiles(root).map((file) => ({ path: file, text: fs.readFileSync(path.join(root, file), 'utf-8') }));
    const violations = findViolations(files, RULES, ALLOWED);
    if (violations.length > 0) {
        for (const v of violations) console.error(`${v.file}:${v.line}: [${v.rule}] ${v.text}`);
        console.error(`\n${violations.length} leftover upstream branding match(es). Rebrand them, or add an entry with a reason to ALLOWED in scripts/check-branding.mjs.`);
        process.exit(1);
    }
    console.log(`No leftover upstream branding in ${files.length} files.`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) {
    main();
}
