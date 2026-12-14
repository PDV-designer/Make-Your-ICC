// One-time "import from ICC Plus 2 desktop" step (issue #7, decision 1).
//
// The fork's productName differs from upstream's, so Electron gives it a
// different userData folder and a user with upstream data starts empty. On the
// fork's first run, if its userData has no IndexedDB data and upstream's
// userData folder has some, the user is offered an import:
//
// 1. Upstream's profile folder is copied to a temporary folder (caches and
//    lock files skipped), so upstream's own data is never opened or changed.
// 2. A hidden window on a session that uses the copy loads export.html on the
//    origin upstream stores its data under (file:// or
//    http://localhost:42007, see decision.js), and exportAllIndexedDB() from
//    js/idb-transfer.js reads every database. The localhost origin is served
//    by an http handler on that session only; no port is opened.
// 3. A hidden window on the fork's default session loads import.html on the
//    file:// origin, which is the origin the fork's main window uses on a
//    first run, and importAllIndexedDB() writes the data.
// 4. The temporary copy is removed. The result is stored under
//    'upstreamImport' in electron-store so the offer is made only once.
const { BrowserWindow, dialog, ipcMain, session } = require('electron');
const fs = require('fs');
const os = require('os');
const path = require('path');
const log = require('electron-log');
const {
    UPSTREAM_PRODUCT_NAME,
    UPSTREAM_PORT,
    upstreamUserDataPath,
    upstreamOrigin,
    hasIndexedDBData,
    decideUpstreamImport,
    shouldCopyProfileEntry,
} = require('./decision');

const STORE_KEY = 'upstreamImport';
const STEP_TIMEOUT_MS = 5 * 60 * 1000;
const DESKTOP_DIR = path.join(__dirname, '..');

function readJson(file) {
    try {
        return JSON.parse(fs.readFileSync(file, 'utf-8'));
    } catch {
        return null;
    }
}

function withTimeout(promise, what) {
    let timer;
    const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error(`${what} did not finish within ${STEP_TIMEOUT_MS / 1000} seconds.`)), STEP_TIMEOUT_MS);
    });
    return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

function copyProfile(sourceDir) {
    const targetDir = fs.mkdtempSync(path.join(os.tmpdir(), 'make-your-icc-import-'));
    fs.cpSync(sourceDir, targetDir, {
        recursive: true,
        filter: (src) => {
            const relative = path.relative(sourceDir, src);
            if (relative === '') return true;
            return shouldCopyProfileEntry(relative.split(path.sep)[0]);
        },
    });
    return targetDir;
}

// Serves export.html and js/idb-transfer.js for http://localhost:42007 inside
// the temporary session, without opening a port.
function serveUpstreamOrigin(ses) {
    const files = {
        '/upstream-import/export.html': { file: path.join(__dirname, 'export.html'), type: 'text/html' },
        '/js/idb-transfer.js': { file: path.join(DESKTOP_DIR, 'js', 'idb-transfer.js'), type: 'text/javascript' },
    };
    ses.protocol.handle('http', (request) => {
        const url = new URL(request.url);
        const entry = url.host === `localhost:${UPSTREAM_PORT}` ? files[url.pathname] : undefined;
        if (!entry) return new Response('Not found', { status: 404 });
        return new Response(fs.readFileSync(entry.file), { headers: { 'content-type': entry.type } });
    });
}

async function exportFromUpstream(profileCopy, origin) {
    const ses = session.fromPath(profileCopy);
    const win = new BrowserWindow({ show: false, webPreferences: { session: ses, contextIsolation: true, nodeIntegration: false } });
    try {
        if (origin === 'file') {
            await win.loadFile(path.join(__dirname, 'export.html'));
        } else {
            serveUpstreamOrigin(ses);
            await win.loadURL(`${origin}/upstream-import/export.html`);
        }
        return await withTimeout(win.webContents.executeJavaScript('exportAllIndexedDB()'), 'Reading the ICC Plus 2 data');
    } finally {
        win.destroy();
        await ses.flushStorageData?.();
    }
}

async function importIntoFork(data) {
    ipcMain.removeHandler('upstream-import:get-data');
    ipcMain.handleOnce('upstream-import:get-data', () => data);
    const win = new BrowserWindow({
        show: false,
        webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false },
    });
    try {
        await win.loadFile(path.join(__dirname, 'import.html'));
        return await withTimeout(win.webContents.executeJavaScript('importFromBridge()'), 'Writing the imported data');
    } finally {
        ipcMain.removeHandler('upstream-import:get-data');
        win.destroy();
        session.defaultSession.flushStorageData();
    }
}

function countRecords(data) {
    let count = 0;
    for (const db of Object.values(data || {})) {
        for (const store of Object.values(db.stores || {})) count += store.records.length;
    }
    return count;
}

// Runs before the main window is created. Never throws: a failure is logged
// and shown to the user, and the app then starts normally.
async function maybeImportFromUpstream({ app, store }) {
    const upstreamDir = upstreamUserDataPath(app.getPath('appData'));
    const decision = decideUpstreamImport({
        importState: store.get(STORE_KEY),
        forkHasData: hasIndexedDBData(app.getPath('userData')),
        upstreamExists: fs.existsSync(upstreamDir),
        upstreamHasData: hasIndexedDBData(upstreamDir),
    });
    log.info(`Upstream import decision: ${decision.reason} (upstream folder: ${upstreamDir}).`);

    if (!decision.offer) {
        if (!store.get(STORE_KEY)) store.set(STORE_KEY, 'not-needed');
        return;
    }

    const choice = dialog.showMessageBoxSync({
        type: 'question',
        buttons: ['Import', 'Skip'],
        defaultId: 0,
        cancelId: 1,
        title: 'Import from ICC Plus 2',
        message: `Do you want to import your saved projects from the ${UPSTREAM_PRODUCT_NAME} desktop app?`,
        detail: `Saved data from ${UPSTREAM_PRODUCT_NAME} was found in:\n${upstreamDir}\n\n` +
            `The data is copied. ${UPSTREAM_PRODUCT_NAME} and its saved projects are not changed. ` +
            `Please close ${UPSTREAM_PRODUCT_NAME} before you continue.\n\n` +
            'This question is only asked once. If you choose Skip, you can still move projects by saving them to a file in ' +
            `${UPSTREAM_PRODUCT_NAME} and loading the file here.`,
    });
    if (choice !== 0) {
        store.set(STORE_KEY, 'declined');
        return;
    }

    let profileCopy;
    try {
        const origin = upstreamOrigin({
            config: readJson(path.join(upstreamDir, 'config.json')),
            migrationFilePending: fs.existsSync(path.join(upstreamDir, 'idb-migration.json')),
        });
        log.info(`Importing upstream data from origin ${origin}.`);
        profileCopy = copyProfile(upstreamDir);
        const data = await exportFromUpstream(profileCopy, origin);
        const databases = await importIntoFork(data);
        const records = countRecords(data);
        store.set(STORE_KEY, 'imported');
        log.info(`Upstream import finished: ${databases} database(s), ${records} record(s).`);
        dialog.showMessageBoxSync({
            type: 'info',
            buttons: ['OK'],
            title: 'Import from ICC Plus 2',
            message: 'The import is finished.',
            detail: `${records} saved item(s) in ${databases} database(s) were imported.`,
        });
    } catch (err) {
        // The state is left unset, so the offer is made again on the next
        // start as long as the fork still has no data of its own.
        log.error('Upstream import failed:', err);
        dialog.showErrorBox('Import from ICC Plus 2 failed',
            `The import did not finish: ${err && err.message ? err.message : err}\n\n` +
            `Close ${UPSTREAM_PRODUCT_NAME} and restart this app to try again. The log file is at ${log.transports.file.getFile().path}.`);
    } finally {
        if (profileCopy) {
            try {
                fs.rmSync(profileCopy, { recursive: true, force: true });
            } catch (err) {
                log.warn(`Could not remove the temporary copy at ${profileCopy}:`, err);
            }
        }
    }
}

module.exports = { maybeImportFromUpstream };
