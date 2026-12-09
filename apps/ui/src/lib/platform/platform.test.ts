import { afterEach, describe, expect, it } from "vitest";
import { PLATFORM_TEXT, platform, selectPlatform } from ".";

afterEach(() => {
  selectPlatform("windows");
});

describe("platform wording", () => {
  it("ships for Windows only", () => {
    expect(Object.keys(PLATFORM_TEXT)).toEqual(["windows"]);
    expect(platform.id).toBe("windows");
  });

  it("every folder sits under the data root", () => {
    for (const folder of Object.values(platform.folders)) expect(folder.startsWith(platform.folders.root)).toBe(true);
  });

  it("is chosen by platform id; an OS without its own wording keeps the Windows wording", async () => {
    // Read through the module: `platform` is a live binding that selectPlatform replaces.
    const mod = await import(".");
    expect(selectPlatform("windows")).toBe(PLATFORM_TEXT.windows);
    expect(mod.platform.id).toBe("windows");
    expect(selectPlatform("generic").id).toBe("windows");
    expect(mod.platform.id).toBe("windows");
  });

  it("names the shortcuts, the verifier command and the GPU build", () => {
    expect(platform.keys.search).toBe("Ctrl K");
    expect(platform.verifyCommand).toBe("aios-verify");
    expect(platform.gpuBuild).toBe("vulkan");
  });
});
