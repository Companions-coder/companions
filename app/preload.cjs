const { contextBridge, ipcRenderer } = require("electron");

function subscribe(channel, listener) {
  const handler = (_, value) => listener(value);
  ipcRenderer.on(channel, handler);
  return () => ipcRenderer.removeListener(channel, handler);
}

const page = new URL(location.href).pathname;
if (page === "/overlay.html") {
  contextBridge.exposeInMainWorld("actor", {
    onState: listener => subscribe("actor:state", listener),
    onTravel: listener => subscribe("actor:travel", listener),
    onFollow: listener => subscribe("actor:follow", listener),
    onPointer: listener => subscribe("actor:pointer", listener),
    hover: hovered => ipcRenderer.send("actor:hover", hovered),
    menu: () => ipcRenderer.send("actor:menu"),
  });
}
