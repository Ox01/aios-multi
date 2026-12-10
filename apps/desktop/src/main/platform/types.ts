import type { ChildProcess } from "node:child_process";
import type { PlatformId } from "@aios/bridge-contract";
import type { MenuItemConstructorOptions } from "electron";

/** How main starts the backend: program, arguments and the (minimal) environment it gets. */
export interface BackendCommand {
  cmd: string;
  args: string[];
  env: NodeJS.ProcessEnv;
  /** Start it in its own process group (POSIX), so the whole tree can be stopped together. */
  detached: boolean;
}

export interface BackendLocation {
  /** True in the installed app, false under `pnpm dev:desktop`. */
  packaged: boolean;
  /** Electron's `process.resourcesPath` (installed app). */
  resourcesPath: string;
  /** The repository root (development). */
  repoRoot: string;
}

/**
 * Everything in Electron main that depends on the operating system. AIOS ships for Windows only;
 * another OS is added by writing one more implementation next to `windows.ts` (docs/platforms.md);
 * a POSIX one reuses `posix.ts`.
 */
export interface DesktopPlatform {
  /** Same ids as the Python platform layer and build/targets.json. */
  readonly id: PlatformId;
  /** True only for an OS AIOS ships for. The installed app refuses to start on any other. */
  readonly shipped: boolean;
  backendCommand(where: BackendLocation): BackendCommand;
  /** The shared log folder of the installed app (backend, evidence writer, main); null in development. */
  logsDir(packaged: boolean): string | null;
  /** Stop the backend and every process it started; settles once they are gone (or killed). */
  stopProcessTree(child: ChildProcess): Promise<void>;
  /** Electron's own folder (Chromium caches, local storage), or null for Electron's default.
   * Must not be the AIOS data folder. */
  userDataDir(): string | null;
  /** The installed app can update itself here (a signed update feed exists for this OS). */
  readonly autoUpdate: boolean;
  /** The application menu, or null to keep Electron's default one. A menu given here never
   * offers the developer tools. */
  applicationMenu(): MenuItemConstructorOptions[] | null;
  /** Ask the OS for the microphone once the page asked for it (true when allowed). */
  askMicrophone(): Promise<boolean>;
}
