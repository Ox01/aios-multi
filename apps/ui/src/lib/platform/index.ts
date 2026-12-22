/**
 * Every operating-system word the screens show, in one place. One file per OS (same ids as
 * `apps/desktop/src/main/platform` and `aios_common.platforms`); the screens stay unchanged. A UI
 * test fails if OS wording appears anywhere else.
 *
 * The OS comes from Electron main, through the preload (`window.aios.platform`), before any screen
 * module loads, so a module may read `platform` when it loads.
 */
import { LINUX } from "./linux";
import { MACOS } from "./macos";
import type { NetworkText, PlatformText } from "./types";
import { WINDOWS } from "./windows";

export type { NetworkText, PlatformText } from "./types";

/** The wording of each OS that has its own, by id. Add an entry when another OS is ported. */
export const PLATFORM_TEXT: Record<string, PlatformText> = { windows: WINDOWS, macos: MACOS, linux: LINUX };

/** The wording of the OS with this id; Windows for an OS without its own wording yet, or when the
 * id is absent (the browser preview). */
export function platformText(id: string | undefined): PlatformText {
  return (id !== undefined && PLATFORM_TEXT[id]) || WINDOWS;
}

/** The id of this installation's OS before any screen module loads: from Electron main through
 * the preload (`window.aios.platform`), or the browser preview's `?platform=macos`. */
function initialId(): string {
  if (typeof window === "undefined") return "windows";
  const fromMain = window.aios?.platform;
  const fromPreview = new URLSearchParams(window.location?.search ?? "").get("platform");
  return fromMain ?? fromPreview ?? "windows";
}

/** The wording for this installation, chosen when this module loads, so a module may keep it in a
 * constant. `selectPlatform` (tests, and the bridge's answer) can still change it. */
export let platform: PlatformText = platformText(initialId());

/** The network names of this installation's OS (`platform.network`), read on each use, so a module
 * may keep it in a constant. */
export const network: NetworkText = new Proxy({} as NetworkText, {
  get: (_target, key) => platform.network[key as keyof NetworkText],
});

/** Use the wording of the OS with this id. An OS without its own wording yet (the development
 * fallback, or a port in progress) keeps the Windows wording. */
export function selectPlatform(id: string): PlatformText {
  platform = platformText(id);
  return platform;
}
