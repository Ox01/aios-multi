import type { EngineBuild } from "../types";

/** Every operating-system word and fact the screens show, for one OS. */
export interface PlatformText {
  /** Same id as `apps/desktop/src/main/platform` and `aios_common.platforms`. */
  id: string;
  /** "Windows" */
  os: string;
  /** Shown next to the version in Settings > About. */
  osVersions: string;
  /** Where keys are kept. */
  keyStore: string;
  /** The user's account on this computer. */
  account: string;
  /** What protects the key store. */
  signIn: string;
  /** Data folders as the user would type them. */
  folders: { root: string; data: string; logs: string; models: string; recoveryPackage: string };
  /** Where the browser preview pretends an export was saved (the desktop app asks the user). */
  exportsFolder: string;
  /** Full-disk encryption, and where to turn it on. */
  diskEncryption: string;
  diskEncryptionSettings: string;
  /** The installer file (the offline model package sits next to it). */
  installer: string;
  /** Path separator for showing file paths. */
  sep: string;
  /** Where the microphone is switched on. */
  soundSettings: string;
  /** Keyboard shortcuts as the screens show them. */
  keys: { search: string; settings: string; sidebar: string };
  /** How an auditor runs the bundled evidence verifier on an export (the file name follows). */
  verifyCommand: string;
  /** The engine build that runs on the graphics card here, as in build/targets.json. */
  gpuBuild: EngineBuild;
}
