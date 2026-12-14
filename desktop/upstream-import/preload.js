// Preload for the hidden import window only.
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('upstreamImportBridge', {
    getData: () => ipcRenderer.invoke('upstream-import:get-data'),
});
