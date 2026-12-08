import type { ChildProcess } from "node:child_process";

/** How long the backend gets to stop on SIGTERM before its process group is killed. */
export const STOP_GRACE_MS = 5_000;

/**
 * What macOS and Linux share (ADR 0018): the backend runs in its own process group (it is spawned
 * detached), so stopping it signals the whole group, including the Python interpreter the dev
 * launcher starts and any child the backend left behind. SIGTERM first, then SIGKILL after a grace
 * period if anything in the group is still there.
 */
export function stopProcessGroup(child: ChildProcess, graceMs = STOP_GRACE_MS): void {
  if (child.pid === undefined || child.exitCode !== null || child.signalCode !== null) return;
  const group = -child.pid;
  try {
    process.kill(group, "SIGTERM");
  } catch {
    child.kill(); // not a group leader (started without detached): the process alone
    return;
  }
  const timer = setTimeout(() => {
    try {
      process.kill(group, "SIGKILL");
    } catch {
      // the group is already gone
    }
  }, graceMs);
  timer.unref();
  child.once("exit", () => clearTimeout(timer));
}
