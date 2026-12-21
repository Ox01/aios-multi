import { afterEach, describe, expect, it, vi } from "vitest";
import { PLATFORM_TEXT, platform, selectPlatform } from ".";

afterEach(() => {
  selectPlatform("windows");
});

describe("platform wording", () => {
  it("has wording for Windows and macOS; Windows until the OS is chosen", () => {
    expect(Object.keys(PLATFORM_TEXT)).toEqual(["windows", "macos"]);
    expect(platform.id).toBe("windows");
  });

  it("every folder sits under the data root, with the OS's own separator", () => {
    for (const text of Object.values(PLATFORM_TEXT)) {
      for (const folder of Object.values(text.folders)) expect(folder.startsWith(text.folders.root)).toBe(true);
      expect(text.folders.root.endsWith(text.sep)).toBe(true);
    }
  });

  it("every OS names the same things", () => {
    const keys = (o: object) => Object.keys(o).sort();
    for (const text of Object.values(PLATFORM_TEXT)) {
      expect(keys(text)).toEqual(keys(PLATFORM_TEXT.windows!));
      expect(keys(text.folders)).toEqual(keys(PLATFORM_TEXT.windows!.folders));
    }
  });

  it("macOS: Keychain, FileVault, the Command key and Metal", () => {
    const mac = selectPlatform("macos");
    expect([mac.keyStore, mac.diskEncryption, mac.keys.search, mac.gpuBuild]).toEqual([
      "the login Keychain",
      "FileVault",
      "⌘K",
      "metal",
    ]);
  });

  it("is chosen by platform id; an OS without its own wording keeps the Windows wording", async () => {
    // Read through the module: `platform` is a live binding that selectPlatform replaces.
    const mod = await import(".");
    expect(selectPlatform("windows")).toBe(PLATFORM_TEXT.windows);
    expect(mod.platform.id).toBe("windows");
    expect(selectPlatform("generic").id).toBe("windows");
    expect(mod.platform.id).toBe("windows");
  });

  it("starts with the OS Electron main gave the window, before any screen module loads", async () => {
    // The preload passes it as window.aios.platform (main's --aios-platform launch argument).
    vi.resetModules();
    const w = window as unknown as { aios?: { platform?: string } };
    w.aios = { platform: "macos" };
    try {
      const fresh = await import(".");
      expect(fresh.platform.id).toBe("macos");
      expect(fresh.platform.network.fileExplorer).toBe("Finder");
    } finally {
      delete w.aios;
      vi.resetModules();
    }
  });

  it("names the shortcuts, the verifier command and the GPU build", () => {
    expect(platform.keys.search).toBe("Ctrl K");
    expect(platform.verifyCommand).toBe("aios-verify");
    expect(platform.gpuBuild).toBe("vulkan");
  });
});
