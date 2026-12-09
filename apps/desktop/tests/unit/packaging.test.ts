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
