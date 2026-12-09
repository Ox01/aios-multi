import type { PlatformText } from "./types";

/** macOS on Apple silicon: being ported, not shipped yet (ADR 0018). */
export const MACOS: PlatformText = {
  id: "macos",
  os: "macOS",
  osVersions: "macOS 15 Sequoia or later on Apple silicon",
  keyStore: "the login Keychain",
  account: "macOS user account",
  signIn: "Mac login password",
  folders: {
    root: "~/Library/Application Support/AIOS/",
    data: "~/Library/Application Support/AIOS/data/",
    logs: "~/Library/Application Support/AIOS/logs/",
    models: "~/Library/Application Support/AIOS/models/",
    recoveryPackage: "~/Library/Application Support/AIOS/recovery.pkg",
  },
  exportsFolder: "~/Documents/AIOS exports",
  diskEncryption: "FileVault",
  diskEncryptionSettings: "System Settings > Privacy & Security",
  installer: "AIOS.dmg",
  sep: "/",
  soundSettings: "System Settings > Sound",
  keys: { search: "⌘K", settings: "⌘,", sidebar: "⌘\\" },
  verifyCommand: "aios-verify",
  gpuBuild: "metal",
};
