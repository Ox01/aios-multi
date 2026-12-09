import { spawn } from "node:child_process";
import { describe, expect, it, vi } from "vitest";

vi.mock("electron", () => ({}));

const alive = (pid: number) => {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
};

async function until(cond: () => boolean, timeoutMs = 5_000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (!cond()) {
    if (Date.now() > deadline) throw new Error("condition not reached");
    await new Promise((r) => setTimeout(r, 25));
  }
}

describe.skipIf(process.platform === "win32")("POSIX process group stop (ADR 0018)", () => {
  it("stops the backend and every process it started", async () => {
    const { stopProcessGroup } = await import("../../src/main/platform/posix.js");
    // A parent that starts a child of its own, like the dev launcher's python starting the backend.
    const parent = spawn("sh", ["-c", "sleep 60 & echo $!; wait"], {
      detached: true,
      stdio: ["ignore", "pipe", "ignore"],
    });
    const grandchild = await new Promise<number>((resolve) =>
      parent.stdout!.once("data", (d: Buffer) => resolve(Number(d.toString().trim()))),
    );
    expect(alive(grandchild)).toBe(true);
    stopProcessGroup(parent, 200);
    await until(() => parent.exitCode !== null || parent.signalCode !== null);
    await until(() => !alive(grandchild)); // the child it started went with it
  });

  it("kills what ignores SIGTERM after the grace period", async () => {
    const { stopProcessGroup } = await import("../../src/main/platform/posix.js");
    const stubborn = spawn("sh", ["-c", "trap '' TERM; sleep 60 & wait"], { detached: true, stdio: "ignore" });
    await new Promise((r) => setTimeout(r, 100));
    stopProcessGroup(stubborn, 200);
    await until(() => stubborn.signalCode !== null || stubborn.exitCode !== null);
  });

  it("does nothing for a process that already ended", async () => {
    const { stopProcessGroup } = await import("../../src/main/platform/posix.js");
    const done = spawn("true", [], { detached: true });
    await new Promise((r) => done.once("exit", r));
    expect(() => stopProcessGroup(done)).not.toThrow();
  });
});

describe("system.platform", () => {
  it("answers from the platform layer without the backend", async () => {
    const { systemHandlers } = await import("../../src/main/ipc/system.js");
    const { currentPlatform } = await import("../../src/main/platform/index.js");
    const backend = {} as never; // never touched
    expect(await systemHandlers["system.platform"]!(backend)).toBe(currentPlatform().id);
  });
});
