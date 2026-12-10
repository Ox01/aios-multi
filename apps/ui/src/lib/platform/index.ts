/**
 * Every operating-system word the screens show, in one place. One file per OS (same ids as
 * `apps/desktop/src/main/platform` and `aios_common.platforms`); the screens stay unchanged. A UI
 * test fails if OS wording appears anywhere else.
 *
 * The OS comes from Electron main (`system.platform()`), chosen once before the first render
 * (`selectPlatform`). Read `platform` while rendering, never when a module loads.
 */
import { MACOS } from "./macos";
import type { NetworkText, PlatformText } from "./types";
import { WINDOWS } from "./windows";

export type { NetworkText, PlatformText } from "./types";

/** The wording of each OS that has its own, by id. Add an entry when another OS is ported. */
export const PLATFORM_TEXT: Record<string, PlatformText> = { windows: WINDOWS, macos: MACOS };

/** The wording for this installation. Windows until `selectPlatform` chooses. */
export let platform: PlatformText = WINDOWS;

/** The network names of this installation's OS (`platform.network`), read on each use, so a module
 * may keep it in a constant. */
export const network: NetworkText = new Proxy({} as NetworkText, {
  get: (_target, key) => platform.network[key as keyof NetworkText],
});

/** Use the wording of the OS with this id. An OS without its own wording yet (the development
 * fallback, or a port in progress) keeps the Windows wording. */
export function selectPlatform(id: string): PlatformText {
  platform = PLATFORM_TEXT[id] ?? WINDOWS;
  return platform;
}
