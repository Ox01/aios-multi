import type { PlatformText } from "./types";

/** Windows 10 and 11: the OS AIOS ships for. */
export const WINDOWS: PlatformText = {
  id: "windows",
  os: "Windows",
  osVersions: "Windows 10 and 11",
  keyStore: "Windows Credential Manager",
  account: "Windows account",
  signIn: "Windows sign-in",
  folders: {
    root: "%LOCALAPPDATA%\\AIOS\\",
    data: "%LOCALAPPDATA%\\AIOS\\data\\",
    logs: "%LOCALAPPDATA%\\AIOS\\logs\\",
    models: "%LOCALAPPDATA%\\AIOS\\models\\",
    recoveryPackage: "%LOCALAPPDATA%\\AIOS\\recovery.pkg",
  },
  exportsFolder: "%USERPROFILE%\\Documents\\AIOS exports",
  diskEncryption: "BitLocker",
  diskEncryptionSettings: "Windows settings",
  installer: "Setup.exe",
  sep: "\\",
  soundSettings: "Windows sound settings",
  keys: { search: "Ctrl K", settings: "Ctrl ,", sidebar: "Ctrl \\" },
  verifyCommand: "aios-verify",
  gpuBuild: "vulkan",
};
