import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";

vi.mock("electron", () => ({}));

const SRC = path.join(import.meta.dirname, "../../src");
const PLATFORM_DIR = path.join(SRC, "main", "platform");
// Reading the OS or naming Windows-only programs and variables belongs in src/main/platform/.
const OS_SPECIFIC =
  /process\.platform|\.exe\b|SystemRoot|LOCALAPPDATA|taskkill|Scripts["/\\]|darwin|Contents\/|\/Library\/|process\.kill\(-|SIGKILL/;

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    return statSync(full).isDirectory() ? files(full) : [full];
  });
}

describe("platform layer", () => {
  it("ships for Windows only; any other OS gets the development fallback", async () => {
    const { platformFor } = await import("../../src/main/platform/index.js");
    expect(platformFor("win32")).toMatchObject({ id: "windows", shipped: true });
    for (const os of ["darwin", "linux"] as const) expect(platformFor(os)).toMatchObject({ shipped: false });
  });

  it("starts backend.exe with a minimal environment in the installed Windows app", async () => {
    const { platformFor } = await import("../../src/main/platform/index.js");
    const cmd = platformFor("win32").backendCommand({ packaged: true, resourcesPath: "R", repoRoot: "X" });
    expect(cmd.cmd).toBe(path.join("R", "backend", "backend.exe"));
    expect(Object.keys(cmd.env).sort()).toEqual(["LOCALAPPDATA", "SystemRoot"]);
  });

  it("keeps OS-specific code inside src/main/platform", () => {
    const offenders = files(SRC)
      .filter((f) => !f.startsWith(PLATFORM_DIR))
      .flatMap((f) =>
        readFileSync(f, "utf8")
          .split("\n")
          .map((line, i) => [line, i + 1] as const)
          .filter(([line]) => OS_SPECIFIC.test(line))
          .map(([, n]) => `${path.relative(SRC, f)}:${n}`),
      );
    expect(offenders).toEqual([]);
  });
});

describe("macOS platform layer (ADR 0018, not shipped)", () => {
  it("starts the bundled backend with only home and temp, in its own process group", async () => {
    const { platformFor } = await import("../../src/main/platform/index.js");
    const mac = platformFor("darwin");
    expect(mac).toMatchObject({ id: "macos", shipped: false, autoUpdate: false });
    const cmd = mac.backendCommand({ packaged: true, resourcesPath: "R", repoRoot: "X" });
    expect(cmd.cmd).toBe(path.join("R", "backend", "backend"));
    expect(Object.keys(cmd.env).sort()).toEqual(["HOME", "TMPDIR"]);
    expect(cmd.detached).toBe(true);
  });

  it("keeps Electron's folder out of the AIOS data folder, and logs where the backend does", async () => {
    const { platformFor } = await import("../../src/main/platform/index.js");
    const mac = platformFor("darwin");
    const logs = mac.logsDir(true)!;
    const data = path.dirname(logs);
    expect(mac.userDataDir()).toBe(path.join(data, "electron"));
    expect(mac.userDataDir()).not.toBe(data);
    expect(mac.logsDir(false)).toBeNull();
  });

  it("has a menu for copy and paste, and no developer tools in it", async () => {
    const { platformFor } = await import("../../src/main/platform/index.js");
    const roles = (platformFor("darwin").applicationMenu() ?? []).map((m) => m.role);
    expect(roles).toEqual(["appMenu", "editMenu", "windowMenu"]);
    expect(roles).not.toContain("viewMenu");
    expect(platformFor("win32").applicationMenu()).toBeNull(); // Windows keeps its menu as before
  });
});

describe("Linux platform layer (ADR 0018, not shipped)", () => {
  it("passes the backend only its home, data, temp and session-bus variables", async () => {
    const { platformFor } = await import("../../src/main/platform/index.js");
    const linux = platformFor("linux");
    expect(linux).toMatchObject({ id: "linux", shipped: false, autoUpdate: false });
    vi.stubEnv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/1000/bus");
    vi.stubEnv("SECRET_TOKEN_OF_SOMETHING_ELSE", "x");
    try {
      const cmd = linux.backendCommand({ packaged: true, resourcesPath: "R", repoRoot: "X" });
      expect(cmd.cmd).toBe(path.join("R", "backend", "backend"));
      expect(Object.keys(cmd.env)).toContain("DBUS_SESSION_BUS_ADDRESS");
      expect(Object.keys(cmd.env)).not.toContain("SECRET_TOKEN_OF_SOMETHING_ELSE");
      expect(cmd.detached).toBe(true);
    } finally {
      vi.unstubAllEnvs();
    }
  });
});
