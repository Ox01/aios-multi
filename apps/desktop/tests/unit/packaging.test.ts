import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";

/** apps/desktop/electron-builder.config.mjs, for one build target (ADR 0018). */
const DESKTOP = path.join(import.meta.dirname, "../..");
const TARGETS = JSON.parse(readFileSync(path.join(DESKTOP, "../../build/targets.json"), "utf8")) as Record<
  string,
  { platform: string; engines: { variants: string[] } }
>;

interface Resource {
  from: string;
  to: string;
}

async function configFor(target: string): Promise<Record<string, unknown> & { extraResources: Resource[] }> {
  vi.resetModules();
  vi.stubEnv("AIOS_TARGET", target);
  return (await import("../../electron-builder.config.mjs")).default;
}

afterEach(() => vi.unstubAllEnvs());

describe("packaging configuration", () => {
  it("ships every engine variant of the target, and no other", async () => {
    const config = await configFor("win-x64");
    const engines = config.extraResources.filter((r) => /^(llama|whisper)\//.test(r.to)).map((r) => r.to);
    const variants = TARGETS["win-x64"].engines.variants;
    expect(engines).toEqual([...variants.map((v) => `llama/${v}`), ...variants.map((v) => `whisper/${v}`)]);
  });

  it("points at files that exist for Windows (installer script, signing hook, icons, verifier)", async () => {
    const config = (await configFor("win-x64")) as Record<string, any>;
    const committed = [
      ...config.extraResources.map((r: Resource) => r.from).filter((from: string) => !/\/(out|dist)\b/.test(from)),
      config.win.icon,
      config.win.signtoolOptions.sign,
      config.nsis.include,
      config.nsis.installerIcon,
    ];
    for (const file of committed) expect(existsSync(path.join(DESKTOP, file)), file).toBe(true);
    expect(config.win.target).toEqual(["nsis"]);
  });

  it("refuses a target whose OS has no packaging configuration yet", async () => {
    const missing = Object.entries(TARGETS).find(
      ([id, t]) =>
        !id.startsWith("$") &&
        !id.startsWith("_") &&
        !existsSync(path.join(DESKTOP, `../../build/platforms/${t.platform}/electron-builder.mjs`)),
    );
    if (!missing) return; // every OS has one
    await expect(configFor(missing[0])).rejects.toThrow(/no packaging configuration/);
  });
});

describe("macOS packaging (unsigned test build)", () => {
  it("makes an arm64 disk image and zip, unsigned, with the microphone reason and the verifier", async () => {
    const config = (await configFor("macos-arm64")) as Record<string, any>;
    expect(config.mac.target).toEqual([
      { target: "dmg", arch: ["arm64"] },
      { target: "zip", arch: ["arm64"] },
    ]);
    expect(config.mac.identity).toBeNull();
    expect(config.mac.extendInfo.NSMicrophoneUsageDescription).toMatch(/dictate/);
    const to = config.extraResources.map((r: Resource) => r.to);
    expect(to).toEqual(
      expect.arrayContaining(["verifier/aios-verify.sh", "llama/metal", "whisper/metal", "test-build.txt"]),
    );
    expect(to).not.toContain("llama/vulkan");
    for (const file of [config.mac.icon, config.mac.entitlements])
      expect(existsSync(path.join(DESKTOP, file)), file).toBe(true);
  });

  it("marks only a target that does not ship as a test build", async () => {
    const windows = await configFor("win-x64");
    expect(windows.extraResources.map((r) => r.to)).not.toContain("test-build.txt");
  });
});

describe("Linux packaging (test build until the package formats are decided)", () => {
  it("makes an unpacked folder and a .tar.gz, with the verifier and the sandbox profile", async () => {
    const config = (await configFor("linux-x64")) as Record<string, any>;
    expect(config.linux.target).toEqual([
      { target: "dir", arch: ["x64"] },
      { target: "tar.gz", arch: ["x64"] },
    ]);
    expect(config.linux.executableName).toBe("aios");
    expect(config.linux.artifactName).toBe("aios-${version}-${arch}.${ext}");
    const to = config.extraResources.map((r: Resource) => r.to);
    expect(to).toEqual(
      expect.arrayContaining(["verifier/aios-verify.sh", "apparmor-aios", "llama/vulkan", "test-build.txt"]),
    );
    for (const r of config.extraResources as Resource[])
      if (r.from.includes("platforms/linux")) expect(existsSync(path.join(DESKTOP, r.from)), r.from).toBe(true);
  });
});
