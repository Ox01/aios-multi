// The Linux part of the packaged app's configuration (ADR 0018). Merged into
// apps/desktop/electron-builder.config.mjs; paths are relative to apps/desktop.
//
// The package formats are not decided yet (ADR 0018, D3): until then a build is an unpacked folder
// and a .tar.gz of it, for internal testing, with no auto-update.
export default function linux({ target }) {
  return {
    extraResources: [
      // Runs the independent evidence verifier on the app's own Node.js runtime.
      { from: "../../build/platforms/linux/aios-verify.sh", to: "verifier/aios-verify.sh" },
      // For Ubuntu 23.10 and later: lets the Electron sandbox start (docs/development/linux.md).
      { from: "../../build/platforms/linux/apparmor-aios", to: "apparmor-aios" },
    ],
    linux: {
      target: target.package.map((format) => ({ target: format, arch: [target.arch] })),
      // Lower-case program name, the Linux convention; the verifier wrapper runs it.
      executableName: "aios",
      // aios-0.1.0-x64.tar.gz; the default name comes from the npm package (@aios/desktop).
      artifactName: "aios-${version}-${arch}.${ext}",
      icon: "../../build/icons/icon.png",
      category: "Office",
      synopsis: "Private AI on this computer",
    },
  };
}
