import os from "node:os";
import path from "node:path";
import { stopProcessGroup } from "./posix.js";
import type { DesktopPlatform } from "./types.js";

/** The AIOS data folder; the same as the Python layer's (aios_common.platforms.linux). */
const dataDir = () => path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), ".local", "share"), "AIOS");

/** What the packaged backend gets from the session: its home and data folders, temp, and the
 * session bus the Secret Service (the key store) is reached on. Nothing else. */
const SESSION_VARIABLES = ["HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "TMPDIR"];

/**
 * Linux: being ported, not shipped yet (ADR 0018). The backend runs in its own process group,
 * like on every POSIX system (posix.ts).
 */
export const linux: DesktopPlatform = {
  id: "linux",
  shipped: false,

  backendCommand({ packaged, resourcesPath, repoRoot }) {
    if (packaged) {
      const env: NodeJS.ProcessEnv = { HOME: os.homedir() };
      for (const name of SESSION_VARIABLES) if (process.env[name]) env[name] = process.env[name];
      return { cmd: path.join(resourcesPath, "backend", "backend"), args: [], env, detached: true };
    }
    return {
      cmd: path.join(repoRoot, ".venv", "bin", "python"),
      args: ["-m", "aios_backend"],
      env: { ...process.env, PYTHONUNBUFFERED: "1" },
      detached: true,
    };
  },

  logsDir(packaged) {
    // Same folder as the backend's logs (aios_common.paths.logs_dir).
    return packaged ? path.join(dataDir(), "logs") : null;
  },

  stopProcessTree(child) {
    stopProcessGroup(child);
  },

  userDataDir() {
    return null; // Electron's default (~/.config/AIOS) is not the AIOS data folder
  },

  // No update feed until the Linux package formats are decided (ADR 0018, D3).
  autoUpdate: false,

  applicationMenu() {
    return null; // Electron's default menu, as on Windows
  },

  async askMicrophone() {
    return true; // the desktop asks on its own, if it asks at all
  },
};
