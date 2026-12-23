// Saves of one drawing go to the server one after another, each with the version the last one returned. Edits that arrive
// while a save is on its way (an opacity slider sends dozens) wait, and only the newest of them is sent. Without this the
// second save carried the old version, was refused, and looked like a change from another tab.
import type { Drawing } from "./tools";

export interface SaveApi { save: (d: Drawing) => Promise<Drawing>; drop: (id: string) => Promise<unknown>; saved: (id: string, version: number) => void; failed: () => void }

export function makeSaveQueue(api: SaveApi) {
  const busy = new Map<string, { next?: Drawing | null }>();       // undefined: nothing waiting; null: delete is waiting
  const version = new Map<string, number>();
  const run = (id: string, d: Drawing | null) => {
    const slot = busy.get(id);
    if (slot) { slot.next = d; return; }
    const mine: { next?: Drawing | null } = {};
    busy.set(id, mine);
    const op = d ? api.save({ ...d, version: version.get(id) ?? d.version }).then((s) => { version.set(id, s.version); api.saved(id, s.version); })
                 : api.drop(id).then(() => { version.set(id, 0); });
    op.then(() => { busy.delete(id); if (mine.next !== undefined) run(id, mine.next); },
            () => { busy.delete(id); version.delete(id); api.failed(); });
  };
  return {
    put: (d: Drawing) => run(d.id, d), remove: (id: string) => run(id, null),
    /** the list was read again: its versions are the truth now */
    reset: (ds: Drawing[]) => { version.clear(); for (const d of ds) version.set(d.id, d.version); },
    idle: () => busy.size === 0,
  };
}
