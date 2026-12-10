import type { PlatformText } from "./types";

/** macOS on Apple silicon: being ported, not shipped yet (ADR 0019). */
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
  // Network security reads Windows only so far (docs/adr/0018-network-security.md): every check on a Mac
  // comes back as not_this_os. The names below are the macOS places a step would point to.
  network: {
    firewall: "macOS Firewall",
    firewallSwitch: "Firewall",
    securityApp: "System Settings",
    firewallPage: "Network › Firewall",
    networks: { domain: "Managed network", private: "Private network", public: "Public network" },
    taskManager: "Activity Monitor",
    taskManagerKeys: "⌘Space, then type Activity Monitor",
    fileExplorer: "Finder",
    installedApps: "Finder › Applications",
    remoteDesktop: "Screen Sharing",
    remoteDesktopPage: "System Settings › General › Sharing",
    fileSharing: "File Sharing",
    sharingPage: "System Settings › General › Sharing",
    accounts: {},
    reasons: {
      needs_administrator:
        "macOS shows this only to an administrator. AIOS never asks for administrator rights, so it could not read it.",
      access_denied: "macOS did not let AIOS read it.",
      not_this_os: "AIOS reads this only on Windows so far.",
      timeout: "macOS did not answer in time. The next check tries again.",
      failed: "macOS answered with an error. The next check tries again.",
    },
  },
};
