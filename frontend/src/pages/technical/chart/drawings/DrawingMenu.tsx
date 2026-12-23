// Right-click on a drawing (TradingView): order, clone, copy, lock, hide, remove, the object tree and its settings.
import { useMemo } from "react";
import { MOD, OrderItems } from "./QuickBar";
import { Popover } from "./Popover";
import { TOOLS, type Drawing } from "./tools";
import { nameOf, type Order } from "./workflow";

export function DrawingMenu({ d, at, anchor, count, lockAll, onClose, onOrder, onClone, onCopy, onLock, onHide, onRemove, onTree, onSettings }: {
  d: Drawing; at: { x: number; y: number }; anchor: HTMLElement | null; count: number; lockAll: boolean; onClose: () => void; onOrder: (o: Order) => void; onClone: () => void; onCopy: () => void;
  onLock: () => void; onHide: () => void; onRemove: () => void; onTree: () => void; onSettings: () => void;
}) {
  // a stand-in for the button a popover hangs from: the point that was clicked
  const point = useMemo(() => {
    const r = anchor?.getBoundingClientRect(), x = (r?.left ?? 0) + at.x, y = (r?.top ?? 0) + at.y;
    return { getBoundingClientRect: () => new DOMRect(x, y, 0, 0), contains: () => false } as unknown as HTMLElement;
  }, [anchor, at.x, at.y]);
  const item = (label: string, run: () => void, o: { key?: string; danger?: boolean; disabled?: boolean } = {}) => (
    <button role="menuitem" className={o.danger ? "danger" : undefined} disabled={o.disabled} onClick={() => { run(); onClose(); }}>{label}{o.key && <span className="key">{o.key}</span>}</button>
  );
  const what = count > 1 ? `${count} drawings` : nameOf(d) ?? TOOLS[d.kind]?.label ?? d.kind;
  return (
    <Popover anchor={point} onClose={onClose} label="Drawing menu" role="menu" width={240}>
      <p className="h">{what}</p>
      {count === 1 && <OrderItems onOrder={(o) => { onOrder(o); onClose(); }} />}
      {item("Clone", onClone)}
      {item("Copy", onCopy, { key: `${MOD}C` })}
      <div className="sep" />
      {item(d.locked ? "Unlock" : "Lock", onLock)}
      {item("Hide", onHide)}
      {item("Object tree", onTree)}
      <div className="sep" />
      {item("Remove", onRemove, { key: "⌫", danger: true, disabled: d.locked || lockAll })}
      {count === 1 && item("Settings…", onSettings)}
    </Popover>
  );
}
