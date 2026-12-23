// The Assumptions section: the deep report's estimates, the ratio frameworks, and which business model each company has.
import { useState } from "react";
import { readParam, writeParams } from "../../app/urlState";
import { Segmented } from "../../daylight/components";
import AssumptionCenter from "./AssumptionCenter";
import BusinessModels from "./BusinessModels";
import RatioFrameworks from "./RatioFrameworks";

type View = "estimates" | "ratios" | "models";
const VIEWS: { id: View; label: string }[] = [{ id: "estimates", label: "Report estimates" }, { id: "ratios", label: "Ratios by industry" }, { id: "models", label: "Business models" }];

export default function AssumptionsPage() {
  const [view, setView] = useState<View>(() => VIEWS.find((v) => v.id === readParam("view"))?.id ?? "estimates");
  const pick = (v: View) => { setView(v); writeParams({ view: v === "estimates" ? null : v }); };
  return (
    <div className="space-y-4">
      <Segmented label="Assumptions view" value={view} onChange={pick} options={VIEWS} />
      {view === "estimates" && <AssumptionCenter />}
      {view === "ratios" && <RatioFrameworks />}
      {view === "models" && <BusinessModels />}
    </div>
  );
}
