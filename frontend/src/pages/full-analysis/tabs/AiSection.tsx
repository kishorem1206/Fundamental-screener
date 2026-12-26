import { aiMethod } from "../words";
import type { FullAnalysis } from "../../../types";

// The rating is the one worked out from the score, never the language model's own, and it says nothing about buying or
// selling (23 Dec 2026: the two differed in 29 of 36 reports, and the labels read "Strong Buy", "Hold" and "Avoid").
const RATING_CFG: Record<string, { color: string; bg: string; label: string }> = {
  STRONG: { color: "var(--accent-green)", bg: "rgba(var(--accent-green-rgb),0.12)", label: "Strong" },
  GOOD:   { color: "var(--accent-gold)", bg: "rgba(var(--accent-gold-rgb),0.12)", label: "Good" },
  FAIR:   { color: "var(--accent-yellow)", bg: "rgba(var(--accent-yellow-rgb),0.12)", label: "Fair" },
  WEAK:   { color: "var(--accent-red)", bg: "rgba(var(--accent-red-rgb),0.10)", label: "Weak" },
  POOR:   { color: "var(--accent-red)", bg: "rgba(var(--accent-red-rgb),0.10)", label: "Poor" },
};

function Pill({ text, color }: { text: string; color: string }) {
  return (
    <span className="inline-block px-2.5 py-0.5 rounded text-xs font-medium"
          style={{ background: `color-mix(in srgb, ${color} 9.4%, transparent)`, color, border: `1px solid color-mix(in srgb, ${color} 18.8%, transparent)` }}>
      {text}
    </span>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 className="text-xs font-semibold uppercase tracking-widest mb-2"
          style={{ color: "var(--text-dim)" }}>
        {title}
      </h4>
      {children}
    </div>
  );
}

export default function AiSection({ analysis }: { analysis: FullAnalysis }) {
  const ai = analysis.ai_analysis;
  const rating = analysis.scores?.overall_rating || analysis.ai_rating;
  const rc = rating ? (RATING_CFG[rating] || null) : null;

  if (!ai || ai.unavailable) {
    return (
      <div className="card p-6 text-center" style={{ color: "var(--text-muted)" }}>
        <div className="text-sm">No AI commentary for this analysis</div>
        <div className="text-xs mt-1">
          {ai?.unavailable || "The language model did not answer in this run. Every figure, score and flag is worked out without it."}
          {ai?.status?.code ? ` Reason code ${ai.status.code}${ai.status.tries?.length ? `, after ${ai.status.tries.length} ${ai.status.tries.length === 1 ? "try" : "tries"}` : ""}.` : ""}
        </div>
      </div>
    );
  }

  /** A part with the model's own sentence, where it wrote one that the checks let through. */
  const say = (part: "executive_summary" | "business_quality_assessment" | "financial_health_summary" | "cash_flow_assessment" | "balance_sheet_assessment" | "management_execution" | "growth_outlook" | "valuation_commentary"): string =>
    [ai[part], ai.readings?.[part]].filter(Boolean).join(" ");

  return (
    <div className="space-y-4">
      {/* Rating hero */}
      {rc && (
        <div className="card p-5 flex items-center gap-5">
          <div className="rounded-2xl p-4 text-center flex-shrink-0"
               style={{ background: rc.bg, border: `1px solid color-mix(in srgb, ${rc.color} 18.8%, transparent)`, minWidth: 90 }}>
            <div className="text-xs uppercase tracking-widest mb-1" style={{ color: "var(--text-dim)" }}>
              Score rating
            </div>
            <div className="text-2xl font-bold" style={{ color: rc.color }}>{rc.label}</div>
          </div>
          {ai.executive_summary && (
            <div className="flex-1 text-sm leading-relaxed"
                 style={{ color: "var(--text-secondary)" }}>
              {say("executive_summary")}
            </div>
          )}
        </div>
      )}

      {/* Detailed sections */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {ai.business_quality_assessment && (
          <div className="card p-4">
            <Section title="Business Quality">
              <p className="text-sm leading-relaxed" style={{ color: "var(--text-secondary)" }}>
                {say("business_quality_assessment")}
              </p>
            </Section>
          </div>
        )}
        {ai.financial_health_summary && (
          <div className="card p-4">
            <Section title="Financial Health">
              <p className="text-sm leading-relaxed" style={{ color: "var(--text-secondary)" }}>
                {say("financial_health_summary")}
              </p>
            </Section>
          </div>
        )}
        {ai.growth_outlook && (
          <div className="card p-4">
            <Section title="Growth Outlook">
              <p className="text-sm leading-relaxed" style={{ color: "var(--text-secondary)" }}>
                {say("growth_outlook")}
              </p>
            </Section>
          </div>
        )}
        {ai.valuation_commentary && (
          <div className="card p-4">
            <Section title="Valuation Commentary">
              <p className="text-sm leading-relaxed" style={{ color: "var(--text-secondary)" }}>
                {say("valuation_commentary")}
              </p>
            </Section>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {([["Cash flow", say("cash_flow_assessment")], ["Balance sheet", say("balance_sheet_assessment")], ["What management said", say("management_execution")]] as const).map(([title, words]) => words ? (
          <div key={title} className="card p-4"><Section title={title}><p className="text-sm leading-relaxed" style={{ color: "var(--text-secondary)" }}>{words}</p></Section></div>
        ) : null)}
        {([["What is not known", ai.key_uncertainties], ["What would prove the thesis wrong", ai.thesis_breakers]] as const).map(([title, lines]) => lines?.length ? (
          <div key={title} className="card p-4"><Section title={title}><ul className="space-y-1 text-sm" style={{ color: "var(--text-secondary)" }}>{lines.map((t, i) => <li key={i}>{t}</li>)}</ul></Section></div>
        ) : null)}
      </div>

      {/* Bull/Bear */}
      {(ai.bull_case || ai.bear_case) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {ai.bull_case && (
            <div className="card p-4"
                 style={{ border: "1px solid rgba(var(--accent-green-rgb),0.25)" }}>
              <Section title="Bull Case">
                {Array.isArray(ai.bull_case) ? (
                  <ul className="space-y-1">
                    {ai.bull_case.map((item: string, i: number) => (
                      <li key={i} className="flex gap-2 text-sm"
                          style={{ color: "var(--text-secondary)" }}>
                        <span style={{ color: "var(--accent-green)", flexShrink: 0 }}>↑</span>
                        {item}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm" style={{ color: "var(--text-secondary)" }}>{ai.bull_case}</p>
                )}
              </Section>
            </div>
          )}
          {ai.bear_case && (
            <div className="card p-4"
                 style={{ border: "1px solid rgba(var(--accent-red-rgb),0.2)" }}>
              <Section title="Bear Case">
                {Array.isArray(ai.bear_case) ? (
                  <ul className="space-y-1">
                    {ai.bear_case.map((item: string, i: number) => (
                      <li key={i} className="flex gap-2 text-sm"
                          style={{ color: "var(--text-secondary)" }}>
                        <span style={{ color: "var(--accent-red)", flexShrink: 0 }}>↓</span>
                        {item}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm" style={{ color: "var(--text-secondary)" }}>{ai.bear_case}</p>
                )}
              </Section>
            </div>
          )}
        </div>
      )}

      {/* Investment thesis */}
      {ai.investment_thesis && ai.investment_thesis.length > 0 && (
        <div className="card p-4">
          <Section title="Investment Thesis">
            <ul className="space-y-1.5">
              {ai.investment_thesis.map((point: string, i: number) => (
                <li key={i} className="flex gap-2 text-sm"
                    style={{ color: "var(--text-secondary)" }}>
                  <span style={{ color: "var(--accent-gold)", flexShrink: 0, marginTop: 1 }}>•</span>
                  {point}
                </li>
              ))}
            </ul>
          </Section>
        </div>
      )}

      {/* Key risks from AI */}
      {ai.key_risks && ai.key_risks.length > 0 && (
        <div className="card p-4">
          <Section title="Key Risks (AI Assessment)">
            <div className="flex flex-wrap gap-2 mt-1">
              {ai.key_risks.map((risk: string, i: number) => (
                <Pill key={i} text={risk} color="var(--accent-red)" />
              ))}
            </div>
          </Section>
        </div>
      )}

      {/* Catalysts from AI — handles both key_catalysts and catalysts field names */}
      {(() => {
        const cats = ai.key_catalysts?.length ? ai.key_catalysts : ai.catalysts;
        if (!cats || cats.length === 0) return null;
        return (
          <div className="card p-4">
            <Section title="Key Catalysts (AI Assessment)">
              <div className="flex flex-wrap gap-2 mt-1">
                {cats.map((cat: string, i: number) => (
                  <Pill key={i} text={cat} color="var(--accent-green)" />
                ))}
              </div>
            </Section>
          </div>
        );
      })()}

      {/* Model disclaimer */}
      <div className="text-xs leading-relaxed p-4 rounded-xl"
           style={{ background: "rgba(var(--text-dim-rgb),0.08)", color: "var(--text-dim)",
                    border: "1px solid var(--border-subtle)" }}>
        {aiMethod(ai)} This is not financial advice, and every figure, score and rating is worked out by the app&apos;s own rules.
        Do your own due diligence before making investment decisions.
      </div>
    </div>
  );
}
