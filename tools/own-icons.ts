/**
 * own-icons — the icons slim carries that lucide does not have, by name.
 *
 * Each is written as lucide writes its own, tags and attributes on a 24 × 24
 * grid, with round caps and joins and strokes 2 wide unless a part says
 * otherwise. `icons.ts` puts them in the table beside lucide's, and refuses
 * a name lucide has.
 */
import type { IconNode } from "./icons";

export const OWN_ICONS: Record<string, IconNode> = {
  /* A bot's head with a headset and boom mic. The head's outline is lighter so
   * its inside does not fill in at small sizes, and the boom clears the jaw by
   * a whole grid unit so the two strokes stay apart. */
  operator: [
    // Antenna: a stem up out of the head, a flag to the left.
    ["path", { d: "M12 6.4V3.4H8" }],
    // Head.
    ["rect", { width: 12, height: 11, x: 6, y: 6.9, rx: 2, "stroke-width": 1.7 }],
    // Eyes.
    ["path", { d: "M9.5 11.4v2" }],
    ["path", { d: "M14.5 11.4v2" }],
    // Earcups.
    ["rect", { width: 3, height: 6, x: 2.5, y: 9.4, rx: 1.5 }],
    ["rect", { width: 3, height: 6, x: 18.5, y: 9.4, rx: 1.5 }],
    // Mic boom: down off the right earcup, around, and in under the chin.
    ["path", { d: "M20.2 15.6v2.5a2.5 2.5 0 0 1-2.5 2.5h-3" }],
  ],
};
