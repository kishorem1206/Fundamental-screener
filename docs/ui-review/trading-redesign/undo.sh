#!/bin/zsh
# Takes the Trading redesign (27 Dec 2026) out of the working folder and nothing else. Run it from the project folder.
# The earlier Named setups change in OpportunitiesPage.tsx, the bond data fix and the report work stay.
# The status line at the foot of the page (27 Dec) goes with it, as it stands on the same files; the ₹ crore fix stays in the backend only.
# First it saves every file of the redesign. To bring the redesign back:
#   tar xzf backend/reports/ui-review/rollback/redesign-files.tgz
set -e
K=backend/reports/ui-review/rollback
test -d frontend/src && test -f $K/OpportunitiesPage.tsx
if [ -e $K/redesign-files.tgz ]; then echo "Already saved once: move $K/redesign-files.tgz away first."; exit 1; fi
changed=(backend/scripts/e2e_drawings.py \
  backend/tests/platform/test_theme_tokens.py \
  frontend/src/app/RunningAnalyses.tsx \
  frontend/src/pages/jobs/JobPopups.tsx \
  frontend/src/pages/fno/styles.css \
  frontend/src/insights/insights.css \
  frontend/src/App.tsx \
  frontend/src/daylight/AppFrame.tsx \
  frontend/src/daylight/Shell.tsx \
  frontend/src/daylight/components.tsx \
  frontend/src/daylight/daylight.css \
  frontend/src/daylight/icons.tsx \
  frontend/src/index.css \
  frontend/src/pages/assistant/AssistantPage.tsx \
  frontend/src/pages/assumptions/AssumptionCenter.tsx \
  frontend/src/pages/assumptions/AssumptionsPage.tsx \
  frontend/src/pages/assumptions/BusinessModels.tsx \
  frontend/src/pages/assumptions/RatioFrameworks.tsx \
  frontend/src/pages/full-analysis/research/ResearchCards.tsx \
  frontend/src/pages/jobs/JobsPage.tsx \
  frontend/src/pages/jobs/jobs.css \
  frontend/src/pages/markets/daily/DailyPage.tsx \
  frontend/src/pages/markets/daily/MoverTable.tsx \
  frontend/src/pages/markets/daily/columns.tsx \
  frontend/src/pages/markets/daily/sections.tsx \
  frontend/src/pages/markets/structure/MarketGuide.tsx \
  frontend/src/pages/markets/structure/MarketIndexDetail.tsx \
  frontend/src/pages/markets/structure/MarketStructurePage.tsx \
  frontend/src/pages/markets/structure/RotationChart.tsx \
  frontend/src/pages/opportunities/OpportunityDetail.tsx \
  frontend/src/pages/setups/CycleMap.tsx \
  frontend/src/pages/setups/SetupChart.tsx \
  frontend/src/pages/setups/SetupDetail.tsx \
  frontend/src/pages/setups/SetupsGuide.tsx \
  frontend/src/pages/setups/SetupsPage.tsx \
  frontend/src/pages/setups/methods.ts \
  frontend/src/pages/stage-screener/StageChart.tsx \
  frontend/src/pages/stage-screener/StageDetail.tsx \
  frontend/src/pages/stage-screener/StageGuide.tsx \
  frontend/src/pages/stage-screener/StageScreener.tsx \
  frontend/src/pages/technical/TechnicalScreener.tsx \
  frontend/src/pages/technical/chart/ChartTab.tsx \
  frontend/src/pages/technical/chart/MtfPanel.tsx \
  frontend/src/pages/technical/chart/alerts/AlertsPanel.tsx \
  frontend/src/pages/technical/chart/drawings/ObjectTree.tsx \
  frontend/src/pages/technical/chart/elliott/ElliottPanel.tsx \
  frontend/src/pages/technical/chart/indicators/DataWindow.tsx \
  frontend/src/pages/technical/chart/indicators/IndicatorMenu.tsx \
  frontend/src/pages/technical/chart/indicators/StrategyTester.tsx \
  frontend/src/pages/technical/chart/layout/LayoutBar.tsx \
  frontend/src/pages/technical/chart/panels/AIRangePanel.tsx \
  frontend/src/pages/technical/chart/panels/MarketPanels.tsx \
  frontend/src/pages/technical/chart/panels/PlanPanel.tsx \
  frontend/src/pages/technical/chart/panels/ResearchPanel.tsx \
  frontend/src/pages/technical/chart/patterns/PatternsPanel.tsx \
  frontend/src/pages/technical/chart/screens/FoHistory.tsx \
  frontend/src/pages/technical/chart/screens/FundamentalScreens.tsx \
  frontend/src/pages/technical/chart/screens/MarketScreens.tsx \
  frontend/src/pages/technical/chart/screens/StockScreens.tsx \
  frontend/src/pages/technical/chart/screens/kit.tsx \
  frontend/src/pages/technical/chart/screens/views.css \
  frontend/src/pages/technical/chart/sector/SectorPanel.tsx \
  frontend/src/pages/technical/chart/shell/Dialogs.tsx \
  frontend/src/pages/technical/chart/shell/Menus.tsx \
  frontend/src/pages/technical/components/BollingerChart.tsx \
  frontend/src/pages/technical/components/BollingerDetail.tsx \
  frontend/src/pages/technical/components/BollingerPage.tsx \
  frontend/src/pages/technical/components/ElliottChart.tsx \
  frontend/src/pages/technical/components/ElliottDetail.tsx \
  frontend/src/pages/technical/components/ElliottHistory.tsx \
  frontend/src/pages/technical/components/ElliottPage.tsx \
  frontend/src/pages/technical/components/MtfChart.tsx \
  frontend/src/pages/technical/components/MtfDetail.tsx \
  frontend/src/pages/technical/components/MtfPage.tsx \
  frontend/src/pages/technical/components/TVScreenerPage.tsx \
  frontend/src/pages/trendlines/TrendlineChart.tsx \
  frontend/src/pages/trendlines/TrendlineEvidence.tsx \
  frontend/src/pages/trendlines/TrendlineGuide.tsx \
  frontend/src/pages/trendlines/TrendlinePage.tsx \
  frontend/src/shared/components/ChartLink.tsx \
  frontend/src/shared/components/CompanyKpis.tsx \
  frontend/src/shared/components/GuideBook.tsx \
  frontend/src/shared/components/SettingsPanel.tsx \
  frontend/src/shared/components/StockGlance.tsx \
  frontend/src/shared/components/metrics/RangeBar.tsx \
  frontend/src/shared/components/metrics/ResultsMoves.tsx \
  frontend/src/shared/components/metrics/ResultsOdds.tsx \
  frontend/src/shared/components/metrics/YourRatios.tsx)
new=(backend/scripts/trading_ui/ \
  frontend/src/app/StatusLine.tsx \
  frontend/src/daylight/status.css \
  frontend/src/pages/jobs/JobStatus.tsx \
  frontend/src/app/pageState.ts \
  frontend/src/daylight/Guide.tsx \
  frontend/src/daylight/GuideReader.tsx \
  frontend/src/daylight/ListParts.tsx \
  frontend/src/daylight/StockView.tsx \
  frontend/src/daylight/TableScroll.tsx \
  frontend/src/daylight/scrollStop.ts \
  frontend/src/daylight/trading.css \
  frontend/src/pages/assumptions/Estimates.tsx \
  frontend/src/pages/markets/structure/chartParts.tsx \
  frontend/src/pages/technical/chart/panels/SidePanel.tsx \
  frontend/src/pages/technical/chart/shell/ToolsMore.tsx \
  frontend/src/pages/technical/components/StockParts.tsx)
opp=frontend/src/pages/opportunities/OpportunitiesPage.tsx
kept=(); for f in $changed; do [ -e $f ] && kept+=($f); done      # JobPopups.tsx became JobStatus.tsx
tar czf $K/redesign-files.tgz $kept $opp $new
git restore -- $changed
cp $K/OpportunitiesPage.tsx $opp
rm -r $new
