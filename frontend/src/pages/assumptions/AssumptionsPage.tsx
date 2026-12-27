// The Assumptions section: the deep report's estimates, the ratio frameworks, and which business model each company has.
import { useEffect, useState } from "react";
import { readParam, writeParams } from "../../app/urlState";
import { onReturn, pushView } from "../../app/pageState";
import { Slot } from "../../daylight/AppFrame";
import { Segmented } from "../../daylight/components";
import { useSide } from "../../daylight/WorkspaceSwitch";
import AssumptionCenter from "./AssumptionCenter";
import BusinessModels from "./BusinessModels";
import RatioFrameworks from "./RatioFrameworks";

type View = "estimates" | "ratios" | "models";
const VIEWS: { id: View; label: string }[] = [{ id: "estimates", label: "Report estimates" }, { id: "ratios", label: "Ratios by industry" }, { id: "models", label: "Business models" }];

export default function AssumptionsPage() {
  const said = (): View => VIEWS.find((v) => v.id === readParam("view"))?.id ?? "estimates";
  const trading = useSide().side === "trading";
  const [view, setView] = useState<View>(said);
  const pick = (v: View) => { setView(v); (trading ? pushView : writeParams)({ view: v === "estimates" ? null : v }); };
  useEffect(() => (trading ? onReturn(() => setView(said())) : undefined), [trading]);
  if (trading) return (
    <>
      <Slot name="tabs"><div role="tablist" aria-label="Assumptions view" className="dl-seg dl-seg-card">
        {VIEWS.map((v) => <button key={v.id} role="tab" aria-selected={v.id === view} onClick={() => pick(v.id)}>{v.label}</button>)}</div></Slot>
      {view === "estimates" && <AssumptionCenter />}
      {view === "ratios" && <RatioFrameworks />}
      {view === "models" && <BusinessModels />}
    </>
  );
  return (
    <div className="space-y-4">
      <Segmented label="Assumptions view" value={view} onChange={pick} options={VIEWS} />
      {view === "estimates" && <AssumptionCenter />}
      {view === "ratios" && <RatioFrameworks />}
      {view === "models" && <BusinessModels />}
    </div>
  );
}
