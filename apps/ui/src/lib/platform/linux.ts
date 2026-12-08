import type { PlatformText } from "./types";

/** Linux: being ported, not shipped yet (ADR 0018). */
export const LINUX: PlatformText = {
  id: "linux",
  os: "Linux",
  osVersions: "64-bit Linux (x86-64) with a desktop session",
  keyStore: "the Secret Service (GNOME Keyring or KWallet)",
  account: "Linux user account",
  signIn: "login password",
  folders: {
    root: "~/.local/share/AIOS/",
    data: "~/.local/share/AIOS/data/",
    logs: "~/.local/share/AIOS/logs/",
    models: "~/.local/share/AIOS/models/",
    recoveryPackage: "~/.local/share/AIOS/recovery.pkg",
  },
  exportsFolder: "~/Documents/AIOS exports",
  diskEncryption: "full-disk encryption (LUKS)",
  diskEncryptionSettings: "your distribution's installer",
  installer: "the AIOS package",
  sep: "/",
  soundSettings: "your desktop's sound settings",
  keys: { search: "Ctrl K", settings: "Ctrl ,", sidebar: "Ctrl \\" },
  verifyCommand: "aios-verify",
  gpuBuild: "vulkan",
};
