// Export and import of every IndexedDB database on the current origin.
// Moved out of renderer.js so that both the file:// to localhost migration in
// renderer.js and the one-time import from the upstream desktop app
// (upstream-import/) use the same code. Plain browser script: it defines two
// globals, exportAllIndexedDB() and importAllIndexedDB(data).
//
// The exported data has the shape
//   { [dbName]: { version, stores: { [storeName]: { keyPath, autoIncrement, records: [{ key, value }] } } } }

async function exportAllIndexedDB() {
    const result = {};
    const dbs = await indexedDB.databases();

    for (const { name, version } of dbs) {
        if (!name) continue;

        const req = indexedDB.open(name, version);

        result[name] = await new Promise((resolve, reject) => {
            req.onerror = () => reject(req.error);
            req.onsuccess = () => {
                const db = req.result;
                const stores = {};
                const storeNames = Array.from(db.objectStoreNames);
                let done = 0;

                if (storeNames.length === 0) {
                    db.close();
                    resolve({ version, stores });
                    return;
                }

                storeNames.forEach((storeName) => {
                    const tx = db.transaction(storeName, 'readonly');
                    const store = tx.objectStore(storeName);
                    const cursorReq = store.openCursor();
                    const records = [];

                    cursorReq.onerror = () => reject(cursorReq.error);
                    cursorReq.onsuccess = () => {
                        const cursor = cursorReq.result;
                        if (cursor) {
                            let key = cursor.key;

                            if (typeof key === 'string' && key.includes('app.asar')) key = key.split('app.asar')[1];
                            records.push({
                                key: key,
                                value: cursor.value
                            });
                            cursor.continue();
                        } else {
                            stores[storeName] = {
                                keyPath: store.keyPath,
                                autoIncrement: store.autoIncrement,
                                records
                            };
                            if (++done === storeNames.length) {
                                db.close();
                                resolve({ version, stores });
                            }
                        }
                    };
                });
            };
        });
    }

    return result;
}

async function importAllIndexedDB(data) {
    if (!data) return;

    for (const [dbName, { version, stores }] of Object.entries(data)) {
        await new Promise((resolve, reject) => {
            const req = indexedDB.open(dbName, version);

            req.onupgradeneeded = () => {
                const db = req.result;
                for (const [storeName, meta] of Object.entries(stores)) {
                    if (!db.objectStoreNames.contains(storeName)) {
                        db.createObjectStore(storeName, {
                            keyPath: meta.keyPath ?? undefined,
                            autoIncrement: meta.autoIncrement ?? false
                        });
                    }
                }
            };

            req.onsuccess = () => {
                const db = req.result;
                const storeNames = Object.keys(stores);
                if (storeNames.length === 0) {
                    db.close();
                    resolve();
                    return;
                }
                try {
                    // One transaction over all stores, so the promise resolves
                    // only after every record has been written.
                    const tx = db.transaction(storeNames, 'readwrite');
                    for (const [storeName, { keyPath, records }] of Object.entries(stores)) {
                        const store = tx.objectStore(storeName);
                        records.forEach(({ key, value }) => {
                            keyPath ? store.put(value) : store.put(value, key);
                        });
                    }
                    tx.oncomplete = () => {
                        db.close();
                        resolve();
                    };
                    tx.onerror = () => reject(tx.error);
                    tx.onabort = () => reject(tx.error);
                } catch (e) {
                    reject(e);
                }
            };

            req.onerror = () => reject(req.error);
        });
    }
}
