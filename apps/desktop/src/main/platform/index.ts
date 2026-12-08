/**
 * The one place in Electron main that looks at the operating system. Everything else asks
 * `currentPlatform()`; a desktop test fails if `process.platform` is read anywhere else.
 */
import { generic } from "./generic.js";
import { macos } from "./macos.js";
import type { DesktopPlatform } from "./types.js";
import { windows } from "./windows.js";

export type { BackendCommand, BackendLocation, DesktopPlatform } from "./types.js";

/** process.platform -> implementation. Add "linux" here when that port exists. */
const BY_NODE_PLATFORM: Partial<Record<NodeJS.Platform, DesktopPlatform>> = { win32: windows, darwin: macos };

export function platformFor(nodePlatform: NodeJS.Platform): DesktopPlatform {
  return BY_NODE_PLATFORM[nodePlatform] ?? generic;
}

export function currentPlatform(): DesktopPlatform {
  return platformFor(process.platform);
}
