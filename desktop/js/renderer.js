// Requires js/idb-transfer.js to be loaded first (exportAllIndexedDB, importAllIndexedDB).
let updateContainer, migrateContainer, downloadButton, cancelButton, appDiv;

document.addEventListener('DOMContentLoaded', async () => {
    updateContainer = document.getElementById('update-container');
    migrateContainer = document.getElementById('migrate-container');
    downloadButton = document.getElementById('download-button');
    cancelButton = document.getElementById('cancel-button');
    appDiv = document.getElementById('app');

    if (location.protocol === 'file:') {
        await migrateFromFileOrigin();
    }

    if (location.host.startsWith('localhost')) {
        await runImportIfNeeded();
    }

    setupUpdaterUI();
});

function setupUpdaterUI() {
    const updatePageUrl = 'https://github.com/PDV-designer/Make-Your-ICC/releases/latest';

    if (window.electron && window.electron.ipcRenderer) {
        window.electron.ipcRenderer.on('update-available', () => {
            appDiv.style.display = 'none';
            updateContainer.classList.remove('hidden');
        });
        
        downloadButton.addEventListener('click', () => {
            window.electron.ipcRenderer.send('open-update-page', updatePageUrl);
            appDiv.removeAttribute('style');
            updateContainer.classList.add('hidden');
        });

        cancelButton.addEventListener('click', () => {
            appDiv.removeAttribute('style');
            updateContainer.classList.add('hidden');
        });
    } else {
        console.log('ipcRenderer is not available');
    }
}

async function migrateFromFileOrigin() {
    if (!window.electron?.ipcRenderer) return;

    appDiv.style.display = 'none';
    migrateContainer.classList.remove('hidden');

    const result = await exportAllIndexedDB();

    window.electron.ipcRenderer.send('idb-exported', result);
    window.electron.ipcRenderer.send('switch-to-localhost');
}

async function runImportIfNeeded() {
    if (!window.electron?.ipcRenderer) return;
    if (localStorage.getItem('idbImportedOnce')) return;

    try {
        appDiv.style.display = 'none';
        migrateContainer.classList.remove('hidden');

        await importToIndexedDB();

        localStorage.setItem('idbImportedOnce', 'true');
        window.electron.ipcRenderer.send('idb-import-success');
    } catch (e) {
        console.error('IDB import failed', e);
        localStorage.removeItem('idbImportedOnce');
    }
}

async function importToIndexedDB() {
    if (!location.host.startsWith('localhost')) return;
    if (!window.electron?.ipcRenderer) return;
    if (localStorage.getItem('idbImportedOnce')) return;

    try {
        const data = await window.electron.ipcRenderer.invoke('get-migrated-idb-data');
        if (!data || Object.keys(data).length === 0) return;

        await importAllIndexedDB(data);
        localStorage.setItem('idbImportedOnce', 'true');
    } catch (err) {
        console.error('IndexedDB import failed:', err);
        localStorage.removeItem('idbImportedOnce');
    }
}

function openDB(name, version) {
    return new Promise((resolve, reject) => {
        const req = indexedDB.open(name, version);
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
    });
}