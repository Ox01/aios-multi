// The macOS part of the packaged app's configuration (ADR 0018). Merged into
// apps/desktop/electron-builder.config.mjs; paths are relative to apps/desktop.
//
// Unsigned until Developer ID signing and notarisation are set up (ADR 0018, D2): such a build is
// for internal testing (see docs/development/macos.md), and it has no auto-update.
export default function macos({ target }) {
  return {
    extraResources: [
      // Runs the independent evidence verifier on the app's own Node.js runtime.
      { from: "../../build/platforms/macos/aios-verify.sh", to: "verifier/aios-verify.sh" },
    ],
    mac: {
      target: target.package.map((format) => ({ target: format, arch: [target.arch] })),
      icon: "../../build/icons/icon.icns",
      category: "public.app-category.productivity",
      // Oldest macOS AIOS runs on: the engines' deployment target (build/engines/build.py).
      // Interim until the minimum macOS version is decided (ADR 0018, D7).
      minimumSystemVersion: "13.3",
      // No signing identity yet (D2). The hardened runtime and its entitlements are prepared.
      identity: null,
      hardenedRuntime: false,
      entitlements: "../../build/platforms/macos/entitlements.mac.plist",
      entitlementsInherit: "../../build/platforms/macos/entitlements.mac.plist",
      extendInfo: {
        // Shown by macOS when dictation first asks for the microphone (ADR 0016).
        NSMicrophoneUsageDescription:
          "AIOS listens only while you dictate. The sound is turned into text on this Mac and is not kept.",
      },
    },
    dmg: {
      title: "AIOS",
    },
  };
}
