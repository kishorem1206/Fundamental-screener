# Rule catalogue

Every rule the summaries would use, with the 14 fields the brief asks for. Nothing here is built. This is the reference for whoever builds a phase: a summary may state only what a rule in this file states.

Read [PAGE_INTERPRETATION_FRAMEWORK.md](PAGE_INTERPRETATION_FRAMEWORK.md) first for the reasoning. Code paths are relative to `backend/app/` unless they start with `frontend/`.

## How to read a rule

**Rule id.** Page group, subject and number, for example `OI_CE_CONCENTRATION_001`. The number changes only when a rule starts to mean something else. A changed threshold or sentence raises the version instead.

**Group.** From your five groups:
1. already calculated in the app
2. can be calculated from stored data
3. needs new logic
4. needs data the app does not collect
5. cannot be known from the data

Groups 4 and 5 have no rules. They are listed in [DATA_DEPENDENCY_AND_GAP_ANALYSIS.md](DATA_DEPENDENCY_AND_GAP_ANALYSIS.md).

**Threshold origin.** Every threshold carries one of four marks. None is without a stated origin.

| Mark | Meaning |
|---|---|
| [app] | The app uses this value today. The rule reads the live setting where one exists |
| [def] | A published definition or plain arithmetic |
| [measured] | Taken from our own stored history. "Pending" means the measurement is part of the phase, and the rule gives no size word until then |
| [choice] | A judgement. It needs your agreement in the phase that builds it, and is listed for you there |

**Evidence grade.**

| Grade | Meaning | Effect on wording |
|---|---|---|
| A | Counted or calculated from complete, final data | Stated plainly |
| B | A classification by a stated rule on complete data | "The app reads this as…" or the limit used |
| C | Small sample, live or partly open data, or an indirect sign | The weakness is said in the same sentence |
| N | Not enough data | No finding. A line under "Data limitations" |

A live count or an open session lowers a rule by one grade.

**Missing data.** An empty input is never zero. The rule gives no finding and adds a line saying what is missing.

**Standard tests.** Every rule has these six: just under each threshold, exactly on it, just over it, one empty input, too little history, and the sentence filled with real values and read for sign and unit. The last field lists what the rule needs beyond them.

**Fixed text only.** Where the sentence field says this, the finding is shown by the app and never sent to the AI.

## Index

167 rules.

| Rule | What it reads | Phase | Group | Scope |
|---|---|---|---|---|
| [SH_FRESHNESS_001](#sh_freshness_001) | How old the data is | A0 | 3 new logic | shared |
| [SH_COVERAGE_001](#sh_coverage_001) | How much of the data is there | A0 | 3 new logic | shared |
| [SH_PRICE_WINDOW_001](#sh_price_window_001) | Price change over the chosen window | A0 | 3 new logic | shared |
| [SH_LIST_MIX_001](#sh_list_mix_001) | What the filtered list is made of | A0 | 3 new logic | shared |
| [SH_LIST_SECTOR_001](#sh_list_sector_001) | Sectors that stand out in a list | A0 | 3 new logic | shared |
| [SH_CONFLICT_001](#sh_conflict_001) | Findings that disagree | A0 | 3 new logic | shared |
| [SH_REPORT_GATE_001](#sh_report_gate_001) | Figures that failed the report check | A0 | 1 already calculated | shared |
| [OI_SCOPE_001](#oi_scope_001) | What the figures cover | A1 | 3 new logic | page |
| [OI_NET_CHANGE_001](#oi_net_change_001) | Net open interest change on each side | A1 | 3 new logic | page |
| [OI_SIDE_BALANCE_001](#oi_side_balance_001) | Which side changed more | A1 | 3 new logic | page |
| [OI_CE_CONCENTRATION_001](#oi_ce_concentration_001) | How concentrated CE additions are | A1 | 3 new logic | page |
| [OI_PE_CONCENTRATION_001](#oi_pe_concentration_001) | How concentrated PE additions are | A1 | 3 new logic | page |
| [OI_TOP_ADDITIONS_001](#oi_top_additions_001) | Strikes that added most | A1 | 3 new logic | page |
| [OI_UNWINDING_001](#oi_unwinding_001) | Positions closed | A1 | 3 new logic | page |
| [OI_ATM_PROXIMITY_001](#oi_atm_proximity_001) | How close to the price the additions are | A1 | 3 new logic | page |
| [OI_STRIKE_POSITION_001](#oi_strike_position_001) | Additions above and below the price | A1 | 3 new logic | page |
| [OI_WINDOW_COMPARE_001](#oi_window_compare_001) | Short window against long window | A1 | 3 new logic | page |
| [OI_DOMINANT_STRIKE_SHIFT_001](#oi_dominant_strike_shift_001) | Has the largest strike moved | A1 | 3 new logic | page |
| [OI_LARGEST_TOTAL_001](#oi_largest_total_001) | Strikes with the most open interest | A1 | 1 already calculated | page |
| [OI_TOTAL_CONCENTRATION_001](#oi_total_concentration_001) | How concentrated all open interest is | A1 | 2 from stored data | page |
| [OI_PCR_LEVEL_001](#oi_pcr_level_001) | Put-call ratio against its own past | A1 | 2 from stored data | page |
| [OI_PCR_CHANGE_001](#oi_pcr_change_001) | Change in the put-call ratio | A1 | 3 new logic | page |
| [OI_PRICE_CONTEXT_001](#oi_price_context_001) | Open interest change beside the price move | A1 | 3 new logic | page |
| [OI_STRIKE_PATTERN_001](#oi_strike_pattern_001) | One option's price and open interest together | A1 | 1 already calculated | page |
| [OI_FUTURES_ACTION_001](#oi_futures_action_001) | Futures open interest beside the price | A1 | 1 already calculated | shared |
| [OI_STRIKE_LINES_001](#oi_strike_lines_001) | Chosen strikes over time | A1 | 3 new logic | page |
| [OI_OVER_TIME_001](#oi_over_time_001) | Option open interest over days | A1 | 3 new logic | page |
| [OI_FUTURES_OVER_TIME_001](#oi_futures_over_time_001) | Futures readings over days | A1 | 3 new logic | page |
| [OI_VIX_CONTEXT_001](#oi_vix_context_001) | India VIX beside the window | A1 | 3 new logic | page |
| [TA_RSI_STATE_001](#ta_rsi_state_001) | RSI level and direction | A2 | 1 already calculated | page |
| [TA_RSI_TF_AGREEMENT_001](#ta_rsi_tf_agreement_001) | RSI across timeframes | A2 | 1 already calculated | page |
| [TA_DIVERGENCE_001](#ta_divergence_001) | RSI divergence | A2 | 1 already calculated | page |
| [TA_MACD_CROSS_001](#ta_macd_cross_001) | MACD crosses | A2 | 1 already calculated | page |
| [TA_MACD_HISTOGRAM_001](#ta_macd_histogram_001) | MACD momentum | A2 | 1 already calculated | page |
| [TA_BB_POSITION_001](#ta_bb_position_001) | Where price sits in the Bollinger Bands | A2 | 1 already calculated | page |
| [TA_BB_WIDTH_001](#ta_bb_width_001) | Contraction and expansion | A2 | 1 already calculated | page |
| [TA_BB_BREAKOUT_001](#ta_bb_breakout_001) | Close outside the bands | A2 | 1 already calculated | page |
| [TA_VOLUME_RATIO_001](#ta_volume_ratio_001) | Volume against its average | A2 | 1 already calculated | shared |
| [TA_MA_POSITION_001](#ta_ma_position_001) | Price against its averages | A2 | 2 from stored data | shared |
| [TA_RANGE_BREAK_001](#ta_range_break_001) | Breaks of a level | A2 | 1 already calculated | page |
| [TA_MTF_AGREEMENT_001](#ta_mtf_agreement_001) | Trend and momentum across timeframes | A2 | 1 already calculated | page |
| [TA_CONFLUENCE_PARTS_001](#ta_confluence_parts_001) | What a confluence score is made of | A2 | 1 already calculated | page |
| [CH_RANGE_MOVE_001](#ch_range_move_001) | What happened in the visible range | A2 | 1 already calculated | page |
| [CH_SECTOR_RS_001](#ch_sector_rs_001) | Stock against its sector and the market | A2 | 1 already calculated | page |
| [CH_PATTERN_STATUS_001](#ch_pattern_status_001) | Candlestick and chart patterns | A2 | 1 already calculated | page |
| [CH_DIAL_001](#ch_dial_001) | Counts of averages and oscillators | A2 | 1 already calculated | page |
| [CH_SEASONAL_001](#ch_seasonal_001) | Months in past years | A2 | 1 already calculated | page |
| [CH_VOLATILITY_GAP_001](#ch_volatility_gap_001) | Implied against actual volatility | A2 | 3 new logic | page |
| [CH_PLAN_CHECK_001](#ch_plan_check_001) | Checks on a planned trade | A2 | 1 already calculated | page |
| [CH_STRATEGY_TEST_001](#ch_strategy_test_001) | Strategy tester result | A2 | 1 already calculated | page |
| [EW_COUNT_001](#ew_count_001) | Elliott count, zone and failure price | A2 | 1 already calculated | page |
| [EW_ALTERNATE_001](#ew_alternate_001) | A close second count | A2 | 1 already calculated | page |
| [EW_BASELINE_001](#ew_baseline_001) | How often zones held | A2 | 1 already calculated | page |
| [TL_STATUS_001](#tl_status_001) | Trendline status and why | A3 | 1 already calculated | page |
| [TL_DISTANCE_001](#tl_distance_001) | Distance from the line | A3 | 1 already calculated | page |
| [TL_TOUCH_QUALITY_001](#tl_touch_quality_001) | Touches and fit | A3 | 1 already calculated | page |
| [TL_SLOPE_001](#tl_slope_001) | How steep the line is | A3 | 2 from stored data | page |
| [TL_VOLUME_001](#tl_volume_001) | Volume near the line | A3 | 1 already calculated | page |
| [TL_TIME_NEAR_001](#tl_time_near_001) | Time spent near the line | A3 | 3 new logic | page |
| [TL_BREAK_001](#tl_break_001) | A close above the line | A3 | 1 already calculated | page |
| [TL_INVALIDATED_001](#tl_invalidated_001) | Lines that no longer hold | A3 | 1 already calculated | page |
| [TL_NEXT_LINE_001](#tl_next_line_001) | The next line above | A3 | 1 already calculated | page |
| [TL_MTF_001](#tl_mtf_001) | Weekly against daily | A3 | 2 from stored data | page |
| [TL_PRESSURE_PARTS_001](#tl_pressure_parts_001) | What the pressure score is made of | A3 | 1 already calculated | page |
| [ST_STAGE_001](#st_stage_001) | Stage and how long | A3 | 1 already calculated | page |
| [ST_CONDITIONS_001](#st_conditions_001) | Conditions met and not met | A3 | 1 already calculated | page |
| [ST_NEXT_001](#st_next_001) | Signs of the next stage | A3 | 1 already calculated | page |
| [ST_RS_001](#st_rs_001) | Relative strength level and direction | A3 | 1 already calculated | shared |
| [OPP_LISTS_001](#opp_lists_001) | Which technical lists are fullest | A3 | 1 already calculated | page |
| [OPP_STOCK_001](#opp_stock_001) | Why one stock is on a list | A3 | 1 already calculated | page |
| [TV_ROWS_001](#tv_rows_001) | Rows from TradingView's screener | A3 | 3 new logic | page |
| [FA_REVENUE_GROWTH_001](#fa_revenue_growth_001) | Revenue growth | A4 | 1 already calculated | page |
| [FA_PROFIT_VS_REVENUE_001](#fa_profit_vs_revenue_001) | Profit growth against revenue growth | A4 | 1 already calculated | page |
| [FA_MARGIN_DIRECTION_001](#fa_margin_direction_001) | Direction of margins | A4 | 1 already calculated | page |
| [FA_RETURNS_001](#fa_returns_001) | Return on capital | A4 | 1 already calculated | page |
| [FA_CASH_CONVERSION_001](#fa_cash_conversion_001) | Profit turned into cash | A4 | 1 already calculated | page |
| [FA_FCF_PATTERN_001](#fa_fcf_pattern_001) | Free cash flow over the years | A4 | 1 already calculated | page |
| [FA_CASH_PATTERNS_001](#fa_cash_patterns_001) | Cash-flow warnings and patterns | A4 | 1 already calculated | page |
| [FA_LEVERAGE_001](#fa_leverage_001) | Debt against equity | A4 | 1 already calculated | page |
| [FA_INTEREST_COVER_001](#fa_interest_cover_001) | Interest cover | A4 | 1 already calculated | page |
| [FA_WORKING_CAPITAL_001](#fa_working_capital_001) | Money tied up in the business | A4 | 1 already calculated | page |
| [FA_BALANCE_FLAGS_001](#fa_balance_flags_001) | Balance-sheet flags | A4 | 1 already calculated | page |
| [FA_INDUSTRY_RULES_001](#fa_industry_rules_001) | The industry's own rules | A4 | 1 already calculated | industry |
| [FA_PEER_POSITION_001](#fa_peer_position_001) | A ratio among comparable companies | A4 | 1 already calculated | industry |
| [FA_VALUATION_PEERS_001](#fa_valuation_peers_001) | Price against earnings and peers | A4 | 1 already calculated | page |
| [FA_PE_HISTORY_001](#fa_pe_history_001) | P/E against its own past | A4 | 1 already calculated | page |
| [FA_QUARTER_001](#fa_quarter_001) | The latest quarter | A4 | 1 already calculated | page |
| [FA_QUARTER_FLAGS_001](#fa_quarter_flags_001) | Quarterly flags | A4 | 1 already calculated | page |
| [FA_EARNINGS_MIX_001](#fa_earnings_mix_001) | Where profit comes from | A4 | 1 already calculated | page |
| [FA_LENDER_QUALITY_001](#fa_lender_quality_001) | Banks and lenders | A4 | 1 already calculated | industry |
| [FA_SCORE_PARTS_001](#fa_score_parts_001) | What lifts and lowers the score | A4 | 1 already calculated | page |
| [FA_PIOTROSKI_001](#fa_piotroski_001) | Nine yes-or-no checks | A4 | 1 already calculated | page |
| [FA_MOAT_001](#fa_moat_001) | Signs of a lasting advantage | A4 | 1 already calculated | page |
| [FA_RISKS_001](#fa_risks_001) | Risks and past improvements | A4 | 1 already calculated | page |
| [FA_CHANGE_LOG_001](#fa_change_log_001) | What changed since the last analysis | A4 | 1 already calculated | page |
| [FA_GUIDANCE_001](#fa_guidance_001) | What management said | A4 | 1 already calculated | page |
| [FA_OWNERSHIP_001](#fa_ownership_001) | Who holds the shares | A4 | 2 from stored data | page |
| [FA_RESULTS_HISTORY_001](#fa_results_history_001) | How the share moved on past results days | A4 | 1 already calculated | page |
| [FA_COMPANY_KPI_001](#fa_company_kpi_001) | The company's own measures | A4 | 1 already calculated | page |
| [FA_DEEP_VALUES_001](#fa_deep_values_001) | Spread between valuation methods | A4 | 1 already calculated | page |
| [FA_NEWS_COUNT_001](#fa_news_count_001) | News in the period | A4 | 1 already calculated | page |
| [CS_CLASS_001](#cs_class_001) | Research class and why | A5 | 1 already calculated | page |
| [CS_GATES_001](#cs_gates_001) | Gates passed and failed | A5 | 1 already calculated | page |
| [CS_DRIVERS_001](#cs_drivers_001) | What the combined number is made of | A5 | 1 already calculated | page |
| [CS_CONFIDENCE_001](#cs_confidence_001) | Data behind the class | A5 | 1 already calculated | page |
| [CS_REWARD_RISK_001](#cs_reward_risk_001) | Distance to the levels above and below | A5 | 1 already calculated | page |
| [CS_QUALITY_CHANGE_001](#cs_quality_change_001) | Quality over the past year | A5 | 1 already calculated | page |
| [CS_CHANGE_001](#cs_change_001) | Change of class | A5 | 2 from stored data | page |
| [QS_RED_FLAGS_001](#qs_red_flags_001) | Warnings on a quick score | A5 | 1 already calculated | page |
| [QS_NEUTRAL_FILL_001](#qs_neutral_fill_001) | Neutral scores that mean "no data" | A5 | 3 new logic | shared |
| [CN_LETTERS_001](#cn_letters_001) | CANSLIM letters | A5 | 1 already calculated | page |
| [CN_MARKET_001](#cn_market_001) | The market letter | A5 | 1 already calculated | page |
| [GL_SECTIONS_001](#gl_sections_001) | One stock across the app | A5 | 1 already calculated | shared |
| [EX_UNIVERSE_001](#ex_universe_001) | What the industry table holds | A5 | 2 from stored data | page |
| [AS_OVERRIDES_001](#as_overrides_001) | Assumptions you changed | A5 | 1 already calculated | page |
| [PF_DATA_GAPS_001](#pf_data_gaps_001) | Is the trade record complete | A6 | 1 already calculated | page |
| [PF_CONCENTRATION_001](#pf_concentration_001) | Weight of the largest holdings | A6 | 2 from stored data | page |
| [PF_SECTOR_001](#pf_sector_001) | Weight by sector | A6 | 1 already calculated | page |
| [PF_CONTRIBUTION_001](#pf_contribution_001) | Which holdings drive the result | A6 | 2 from stored data | page |
| [PF_TODAY_001](#pf_today_001) | Today against the Nifty | A6 | 1 already calculated | page |
| [PF_REALISED_UNREALISED_001](#pf_realised_unrealised_001) | Booked and open results | A6 | 1 already calculated | page |
| [PF_BENCHMARK_001](#pf_benchmark_001) | Return against the index | A6 | 1 already calculated | page |
| [PF_PAYOFF_001](#pf_payoff_001) | Wins, losses and break-even | A6 | 1 already calculated | page |
| [PF_DRAWDOWN_001](#pf_drawdown_001) | Falls from a peak | A6 | 1 already calculated | page |
| [PF_CORRELATION_001](#pf_correlation_001) | Holdings that move together | A6 | 1 already calculated | page |
| [PF_REVIEW_COUNTS_001](#pf_review_counts_001) | What the review page lists | A6 | 1 already calculated | page |
| [PF_CHARGES_001](#pf_charges_001) | Cost of trading | A6 | 1 already calculated | page |
| [PF_TAX_001](#pf_tax_001) | Use of the yearly exemption | A6 | 1 already calculated | page |
| [PF_BUCKET_001](#pf_bucket_001) | Results by holding period, sector, weekday | A6 | 3 new logic | page |
| [PF_BREADTH_001](#pf_breadth_001) | How many holdings are in profit | A6 | 1 already calculated | page |
| [PF_GLOBAL_001](#pf_global_001) | Foreign shares and crypto | A6 | 1 already calculated | page |
| [PF_PROJECTION_001](#pf_projection_001) | What drives the projection | A6 | 3 new logic | page |
| [PF_POSITIONS_001](#pf_positions_001) | Positions snapshot | A6 | 1 already calculated | page |
| [MK_BREADTH_001](#mk_breadth_001) | Rising and falling shares | A7 | 1 already calculated | page |
| [MK_SIZE_GAP_001](#mk_size_gap_001) | Large companies against the rest | A7 | 1 already calculated | page |
| [MK_AVERAGES_001](#mk_averages_001) | Shares above their averages | A7 | 1 already calculated | page |
| [MK_HIGHS_LOWS_001](#mk_highs_lows_001) | New highs and lows | A7 | 1 already calculated | page |
| [MK_SECTORS_001](#mk_sectors_001) | Sectors that led and lagged | A7 | 1 already calculated | page |
| [MK_PARTICIPATION_001](#mk_participation_001) | Volume and delivery behind the moves | A7 | 1 already calculated | page |
| [MK_SHORTLIST_001](#mk_shortlist_001) | What the research shortlist asks for | A7 | 3 new logic | page |
| [MS_CONDITION_001](#ms_condition_001) | Condition of the market | A7 | 1 already calculated | page |
| [MS_ROTATION_001](#ms_rotation_001) | Where sectors stand | A7 | 1 already calculated | page |
| [MS_BREADTH_INDEX_001](#ms_breadth_index_001) | Breadth inside one index | A7 | 1 already calculated | page |
| [MC_RATES_001](#mc_rates_001) | Rates and inflation | A7 | 2 from stored data | page |
| [MC_FLOWS_001](#mc_flows_001) | Foreign flows and the rupee | A7 | 2 from stored data | page |
| [MC_FRESHNESS_001](#mc_freshness_001) | Readings that are old | A7 | 1 already calculated | page |
| [RC_RESULTS_001](#rc_results_001) | Results reported on a day | A7 | 1 already calculated | page |
| [DV_EXPECTED_MOVE_001](#dv_expected_move_001) | Range implied by option prices | A7 | 1 already calculated | page |
| [DV_IV_STANDING_001](#dv_iv_standing_001) | Volatility against its own past | A7 | 1 already calculated | page |
| [DV_IV_GAP_001](#dv_iv_gap_001) | Implied against recent actual movement | A7 | 1 already calculated | page |
| [DV_TERM_SKEW_001](#dv_term_skew_001) | Near against far, PE against CE | A7 | 3 new logic | page |
| [DV_STRADDLE_RECORD_001](#dv_straddle_record_001) | Past expiries against the straddle's cost | A7 | 1 already calculated | page |
| [DV_STRADDLE_PRICE_001](#dv_straddle_price_001) | How the watched straddle moved | A7 | 3 new logic | page |
| [DV_LIVE_CHARTS_001](#dv_live_charts_001) | The charts shown | A7 | 3 new logic | page |
| [DV_CHAIN_QUALITY_001](#dv_chain_quality_001) | Can the quotes be trusted | A7 | 2 from stored data | page |
| [DV_LIST_COUNTS_001](#dv_list_counts_001) | F&O names by reading | A7 | 3 new logic | page |
| [DV_SIGNAL_RECORD_001](#dv_signal_record_001) | Record of one technical signal | A7 | 1 already calculated | page |
| [DV_STRATEGY_001](#dv_strategy_001) | A strategy's payoff | A7 | 1 already calculated | page |
| [DV_BIGMOVE_001](#dv_bigmove_001) | Checks for a big move | A7 | 1 already calculated | page |
| [DV_BACKTEST_001](#dv_backtest_001) | What a backtest showed | A7 | 1 already calculated | page |
| [FL_VIEW_001](#fl_view_001) | Participants' positions | A7 | 1 already calculated | page |
| [FL_OPPOSITE_001](#fl_opposite_001) | Participants on opposite sides | A7 | 3 new logic | page |
| [FL_CASH_001](#fl_cash_001) | Cash-market flows | A7 | 1 already calculated | page |
| [CA_EVENTS_001](#ca_events_001) | Events ahead | A7 | 1 already calculated | page |
| [MD_BRIEF_001](#md_brief_001) | The day in fixed sentences | A7 | 1 already calculated | page |
| [DK_POSITIONS_001](#dk_positions_001) | Open option positions | A7 | 1 already calculated | page |
| [DK_ORDERS_001](#dk_orders_001) | Orders today | A7 | 1 already calculated | page |

## A0. Shared rules

Used by every page. They set the frame of a summary: how fresh the data is, how much of it is there, and which findings disagree.

### SH_FRESHNESS_001

**How old the data is** · version 1 · **built 24 December 2026** · group 3 new logic · shared rule

| Field | |
|---|---|
| Page | every page |
| Metric inputs | date or time of each source; finished sessions since; whether the count is still running |
| Formula and source | age = finished sessions after the data's day |
| Required data | a date from each source |
| Thresholds and their origin | daily prices are read again after every session [app] (`stale_sessions`) |
| Conditions and result classes | FINAL; PROVISIONAL; MIXED_DATES; STALE; UNKNOWN |
| Supporting evidence | date of every source |
| Contradictory evidence | a newer date on one source than on another |
| Missing data | said in words; today's date is never put in its place |
| Evidence grade | A |
| Sentence | {source} are final figures of {as_of}. <br> {source} are running figures up to {as_of}. The exchange's final figures can differ. <br> Not all figures are from the same day: {dates}. <br> {source} are from {as_of}, and {behind} sessions have finished since. <br> All sentences are in `registry.py`. |
| Limit always stated | Says when the data is from, not whether it is right. |
| Tests beyond the standard set | weekend; holiday; open session; two sources a week apart; no date |

### SH_COVERAGE_001

**How much of the data is there** · version 1 · **built 24 December 2026** · group 3 new logic · shared rule

| Field | |
|---|---|
| Page | every page |
| Metric inputs | readings tried; readings that came back without data |
| Formula and source | covered = made ÷ tried |
| Required data | the list of readings tried |
| Thresholds and their origin | the Combined Score's cut for low coverage, convergence/score.py [app] (`coverage_thin_pct`) |
| Conditions and result classes | PARTIAL; THIN; FULL |
| Supporting evidence | names of what is missing |
| Contradictory evidence | none |
| Missing data | this rule reports what is missing |
| Evidence grade | A |
| Sentence | {missing} of {asked} readings could not be made: {names}. <br> Most of this page could not be read: {missing} of {asked} readings are missing ({names}). |
| Limit always stated | Coverage is not reliability. |
| Tests beyond the standard set | none missing; one missing; all missing; a zero is not missing |

### SH_PRICE_WINDOW_001

**Price change over the chosen window** · version 1 · **built 24 December 2026** · group 3 new logic · shared rule

| Field | |
|---|---|
| Page | Open interest, Live charts, Straddles, chart workspace, AI range |
| Metric inputs | price at both ends; yearly volatility at the start (India VIX for NIFTY, at-the-money IV for the others) |
| Formula and source | end ÷ start − 1; usual move = volatility ÷ √252 × √(sessions, or minutes ÷ 375 within a day) |
| Required data | both prices |
| Thresholds and their origin | a quarter of normally distributed moves are smaller [def] (`price_little`); about one normally distributed move in ten is larger [def] (`price_large`) |
| Conditions and result classes | LITTLE_CHANGED; ROSE; FELL; ROSE_LARGE; FELL_LARGE |
| Supporting evidence | both prices, the usual move |
| Contradictory evidence | running prices |
| Missing data | without volatility the change is stated without a size word |
| Evidence grade | A |
| Sentence | {ctx.instrument} changed little {ctx.window}: {start} to {end}, {pct_signed}. <br> {ctx.instrument} rose {pct} {ctx.window}, from {start} to {end}. <br> {ctx.instrument} fell {pct} {ctx.window}, from {start} to {end}. <br> {ctx.instrument} rose {pct} {ctx.window}, from {start} to {end}, a large move for that time. <br> All sentences are in `registry.py`. |
| Limit always stated | Says how far the price moved, never why. |
| Tests beyond the standard set | 15 minutes, one day and ten days; no volatility; zero change |

### SH_LIST_MIX_001

**What the filtered list is made of** · version 1 · **built 24 December 2026** · group 3 new logic · shared rule

| Field | |
|---|---|
| Page | every list and screener |
| Metric inputs | class of each row that passes the filters; rows before filtering |
| Formula and source | count and share per class on the filtered rows |
| Required data | the filters, applied again by the server |
| Thresholds and their origin | the count the app treats as too few for a straddle or backtest record [app] (`list_few_rows`); a majority [def] (`list_mostly_pct`) |
| Conditions and result classes | MOSTLY; MIXED; TOO_FEW; EMPTY |
| Supporting evidence | rows shown, rows before filtering, count per class |
| Contradictory evidence | counts elsewhere on the page that ignore the filters |
| Missing data | rows without a class are counted as not rated |
| Evidence grade | A |
| Sentence | {shown} of {all} stocks pass the filters. Most of them, {count}, are {group}. <br> {shown} of {all} stocks pass the filters. The largest group, with {count}, is {group}. <br> {shown} of {all} stocks pass the filters, and all of them are {group}. <br> {shown} of {all} stocks pass the filters, too few to describe as a group. <br> No stock passes the filters. |
| Limit always stated | Describes the list, not the merit of any stock in it. |
| Tests beyond the standard set | no filter; no rows; 19 and 20 rows; rows with no class |

### SH_LIST_SECTOR_001

**Sectors that stand out in a list** · version 1 · **built 24 December 2026** · group 3 new logic · shared rule

| Field | |
|---|---|
| Page | every list and screener |
| Metric inputs | sector of each shown row and of the whole list |
| Formula and source | share in the list ÷ share in the whole |
| Required data | 20 rows, and 5 in the sector |
| Thresholds and their origin | twice the usual share [choice] (`sector_times`); one or two stocks do not make a sector stand out [choice] (`sector_rows`); as SH_LIST_MIX_001 [app] (`list_few_rows`) |
| Conditions and result classes | OVER_REPRESENTED; NONE; TOO_FEW |
| Supporting evidence | both shares and both counts |
| Contradictory evidence | a sector with few listed companies |
| Missing data | stocks without a sector are left out and counted |
| Evidence grade | B |
| Sentence | {sector} makes up {share} of this list, against {usual} of all stocks. |
| Limit always stated | A large share can come from the filter itself. |
| Tests beyond the standard set | a sector filter keeps the rule silent; 4 and 5 rows; no sector |

### SH_CONFLICT_001

**Findings that disagree** · version 1 · **built 24 December 2026** · group 3 new logic · shared rule

| Field | |
|---|---|
| Page | every page |
| Metric inputs | the findings made; the pairs in PAIRS |
| Formula and source | a declared pair whose classes match becomes a link |
| Required data | both findings, on the same side and window, of grade A or B before a running count lowers them |
| Thresholds and their origin | none |
| Conditions and result classes | CONFLICTS; TOGETHER; NO_LINK |
| Supporting evidence | ids of both findings |
| Contradictory evidence | none |
| Missing data | one side missing makes no link |
| Evidence grade | B |
| Sentence | {first} and {second} point in different directions. |
| Limit always stated | Only pairs listed here are compared, so no link does not mean agreement. |
| Tests beyond the standard set | opposite; same direction; other side; one missing |

### SH_REPORT_GATE_001

**Figures that failed the report check** · version 1 · **built 24 December 2026** · group 1 already calculated · shared rule

| Field | |
|---|---|
| Page | every tab of a full analysis |
| Metric inputs | stored result of reporting/report_check.py |
| Formula and source | a figure marked MISMATCH is taken out before any rule reads it |
| Required data | the stored check |
| Thresholds and their origin | none |
| Conditions and result classes | HELD_BACK; OK |
| Supporting evidence | the figure and the values that differ |
| Contradictory evidence | none |
| Missing data | no stored check: a limit says the figures are not yet checked |
| Evidence grade | A |
| Sentence | {figures} left out, because two sources give different values. |
| Limit always stated | Covers only the figures the report check compares. |
| Tests beyond the standard set | one mismatch; none; no check stored |


## A1. Open interest

Open interest (OI) counts positions still open. NSE's and BSE's figures, and so the app's, are **in shares, not contracts**: one NIFTY contract is 65 shares. A rise means more open positions. It does not say who bought and who sold, because every position has both.

**Usual size of a one-day OI change, by days to expiry.** Measured on 24 December 2026 from the stored daily chains (5 May 2025 to 23 December 2026) on exactly what the page shows: the nearest expiry, 10 strikes each side of the page's centre. That centre is the strike nearest the futures-based forward price, not the index. Expiry days and the day after are left out. Figures are lower quarter / middle / upper quarter.

| Symbol | Days to expiry | Past days | Top-3 share of additions | Share within 2 strikes | Net change as % of starting OI (either direction) |
|---|---|---|---|---|---|
| NIFTY | 1–2 | 95 | 45 / 51 / 57% | 34 / 47 / 57% | 9 / 24 / 56% |
| NIFTY | 3–4 | 88 | 44 / 49 / 55% | 32 / 42 / 52% | 8 / 24 / 55% |
| NIFTY | 5–7 | 119 | 42 / 47 / 51% | 32 / 39 / 46% | 22 / 45 / 84% |
| SENSEX | 1–2 | 145 | 39 / 43 / 47% | 25 / 32 / 40% | 36 / 74 / 133% |
| SENSEX | 3–4 | 76 | 42 / 46 / 50% | 30 / 39 / 53% | 18 / 47 / 99% |
| SENSEX | 5–7 | 81 | 41 / 47 / 52% | 38 / 46 / 52% | 81 / 137 / 197% |
| BANKNIFTY | 1–2 | 19 (under 60: not used) | 43 / 51 / 60% | 37 / 48 / 57% | 8 / 14 / 22% |
| BANKNIFTY | 3–4 | 19 (not used) | 43 / 52 / 58% | 35 / 44 / 54% | 4 / 11 / 30% |
| BANKNIFTY | 5–7 | 52 (not used) | 46 / 53 / 57% | 34 / 48 / 54% | 5 / 10 / 24% |
| BANKNIFTY | 8–14 | 96 | 51 / 57 / 66% | 37 / 52 / 64% | 3 / 7 / 15% |
| BANKNIFTY | 15 or more | 199 | 51 / 56 / 64% | 31 / 43 / 55% | 3 / 8 / 16% |

**Corrected on 24 December 2026, while building A0a.** The first table centred its strikes on the index and still held the days after an expiry, although it said otherwise. Its ranges were therefore too wide, for example 30 to 92% for NIFTY 5 to 7 days before expiry.

What this shows:
- One fixed threshold would be wrong. A 50% rise is ordinary for NIFTY five days before expiry and very large for BANKNIFTY three weeks before.
- The daily table does not apply within a day. Saved minutes began on 24 December 2026, so size words for 15 minutes or an hour stay off until 60 sessions exist (about the end of March 2027). The changes themselves are shown from the first day.
- The table is in `backend/app/insights/rules/oi.py`, with its date. It is measured again every quarter, and a new table raises the version of the rules that use it.

**Levels, and additions near the price, use no stored table.** The put-call ratio, the share held by the top three strikes, totals over days, and the share within two strikes are compared with the symbol's own closes of the last two years that were equally far from expiry. This is worked out on each click (`backend/app/fno/analysis/usual.py`). It needs 60 such days and is used only once the day is over. The "Share within 2 strikes" column above is therefore for reference only.

**Futures around a monthly expiry.** Measured on 8 symbols over 2026: the current month's open interest changes by 3% or more on 45% of days that are five sessions before its expiry, on 82 to 100% of the days after that, and on about 20% of ordinary days. Expiry days are never read. The five sessions before are left out when one month alone is ticked, and get a lower grade when both are.

### OI_SCOPE_001

**What the figures cover** · version 2 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change, Open interest |
| Metric inputs | expiries, strike range, start and end |
| Formula and source | read back from the choices |
| Required data | the page's choices |
| Thresholds and their origin | none |
| Conditions and result classes | SHOWN_STRIKES; ALL_STRIKES; HELD; HELD_AND_CHANGE |
| Supporting evidence | number of strikes, both ends, expiries |
| Contradictory evidence | none |
| Missing data | a choice that cannot be applied stops the summary with a reason |
| Evidence grade | A; one lower while counts are running |
| Sentence | Totals cover the {count} strikes shown, {low} to {high}, in shares. The put-call ratio on the page covers all strikes. <br> Totals cover all {count} strikes, in shares. <br> The figures cover all {count} strikes of the expiries chosen, in shares. <br> The figures cover all {count} strikes of the expiries chosen, in shares. Only the net changes are of the {shown} strikes shown, {low} to {high}. |
| Limit always stated | With no start chosen, the page compares with the previous close, although its slider reads 9:15 AM. |
| Tests beyond the standard set | no start; chosen start; two expiries; a new expiry; expiry day |

### OI_NET_CHANGE_001

**Net open interest change on each side** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | open interest per shown strike at start and end |
| Formula and source | net = Σ(end − start); net % = net ÷ Σ start |
| Required data | both ends for the same contracts |
| Thresholds and their origin | 9 in 10 daily changes of NIFTY and SENSEX in our history are larger [choice] (`oi_little_pct`); lower and upper quarter of the symbol's own history for the same days to expiry (OI_USUAL in rules/oi.py, 24 Dec 2026) [measured]; the app's own minimum in fno/analysis/history.py [app] (`oi_past_days`); before this the day is not over, so a day's usual size does not apply [choice] (`oi_day_done`) |
| Conditions and result classes | ROSE; ROSE_USUAL; ROSE_LARGER_THAN_USUAL; ROSE_SMALLER_THAN_USUAL; FELL; FELL_USUAL; FELL_LARGER_THAN_USUAL; FELL_SMALLER_THAN_USUAL; LITTLE_CHANGED; NEW |
| Supporting evidence | start, additions, closings, net, usual range |
| Contradictory evidence | a running count, which can be far above the final one |
| Missing data | no open interest at the start: said as new, without a percentage |
| Evidence grade | A; one lower while counts are running |
| Sentence | {side} open interest rose by {net} shares ({pct}) across the strikes shown. <br> {side} open interest fell by {net} shares ({pct}) across the strikes shown. <br> {side} open interest changed little across the strikes shown: {net_signed} shares, {pct_signed}. <br> {side} open interest is {net} shares across the strikes shown, and none was open at the start. <br> All sentences are in `registry.py`. |
| Limit always stated | More open positions does not mean more buyers or more sellers. |
| Tests beyond the standard set | 0.99% and 1.00%; zero at the start; NIFTY 5 days and 1 day before expiry; no history |

### OI_SIDE_BALANCE_001

**Which side changed more** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | net change of CE and PE |
| Formula and source | (PE − CE) ÷ (\|PE\| + \|CE\|), read only after the signs |
| Required data | OI_NET_CHANGE_001 on both sides, both past its dead band |
| Thresholds and their origin | with equal signs one side moved at least three times the other [def] (`oi_far`); within 1.2 times of each other [choice] (`oi_even`) |
| Conditions and result classes | BOTH_ROSE_CE_MORE; BOTH_ROSE_CE_FAR_MORE; BOTH_ROSE_PE_MORE; BOTH_ROSE_PE_FAR_MORE; BOTH_FELL_CE_MORE; BOTH_FELL_CE_FAR_MORE; BOTH_FELL_PE_MORE; BOTH_FELL_PE_FAR_MORE; BOTH_ROSE_EVENLY; BOTH_FELL_EVENLY; OPPOSITE_CE_ROSE; OPPOSITE_PE_ROSE; LITTLE_CHANGED |
| Supporting evidence | both net changes |
| Contradictory evidence | opposite signs, where a ratio has no meaning |
| Missing data | one side missing or little changed: no finding |
| Evidence grade | B; one lower while counts are running |
| Sentence | Open interest, the count of positions still open, rose on both sides, more in CE: {larger} shares against {smaller}. <br> Open interest, the count of positions still open, rose on both sides, far more in CE: {larger} shares against {smaller}. <br> Open interest, the count of positions still open, rose on both sides, more in PE: {larger} shares against {smaller}. <br> Open interest, the count of positions still open, rose on both sides, far more in PE: {larger} shares against {smaller}. <br> All sentences are in `registry.py`. |
| Limit always stated | The balance alone misleads: it reads the same when one side adds and when the other closes. |
| Tests beyond the standard set | both up; both down; opposite; exactly 3 to 1; one side zero |

### OI_CE_CONCENTRATION_001

**How concentrated CE additions are** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | CE open interest change of each strike shown; days to expiry |
| Formula and source | top-3 share = the three largest rises ÷ all rises |
| Required data | at least 10 strikes and 4 rises; rises larger than falls |
| Thresholds and their origin | lower and upper quarter of the symbol's own history for the same days to expiry (OI_USUAL in rules/oi.py, 24 Dec 2026) [measured]; the app's own minimum in fno/analysis/history.py [app] (`oi_past_days`); with fewer strikes the share is high by itself [choice] (`oi_few_strikes`) |
| Conditions and result classes | CONCENTRATED; USUAL; SPREAD_OUT; NO_HISTORY; MOSTLY_CLOSING |
| Supporting evidence | the share, all additions, the usual range |
| Contradictory evidence | falls on the same side; a narrow strike range |
| Missing data | too few strikes or rises: no share is given, and the page says why |
| Evidence grade | B; one lower while counts are running |
| Sentence | The three largest CE additions are {share} of all CE additions, more concentrated than usual this close to expiry. <br> The three largest CE additions are {share} of all CE additions, a usual share this close to expiry. <br> The three largest CE additions are {share} of all CE additions, more spread out than usual this close to expiry. <br> The three largest CE additions are {share} of all CE additions. |
| Limit always stated | A share of additions says nothing about their size. |
| Tests beyond the standard set | last 15 minutes of 24 Dec 2026 is MOSTLY_CLOSING; 9 and 10 strikes; ties |

### OI_PE_CONCENTRATION_001

**How concentrated PE additions are** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | PE open interest change of each strike shown; days to expiry |
| Formula and source | top-3 share = the three largest rises ÷ all rises |
| Required data | at least 10 strikes and 4 rises; rises larger than falls |
| Thresholds and their origin | lower and upper quarter of the symbol's own history for the same days to expiry (OI_USUAL in rules/oi.py, 24 Dec 2026) [measured]; the app's own minimum in fno/analysis/history.py [app] (`oi_past_days`); with fewer strikes the share is high by itself [choice] (`oi_few_strikes`) |
| Conditions and result classes | CONCENTRATED; USUAL; SPREAD_OUT; NO_HISTORY; MOSTLY_CLOSING |
| Supporting evidence | the share, all additions, the usual range |
| Contradictory evidence | falls on the same side; a narrow strike range |
| Missing data | too few strikes or rises: no share is given, and the page says why |
| Evidence grade | B; one lower while counts are running |
| Sentence | The three largest PE additions are {share} of all PE additions, more concentrated than usual this close to expiry. <br> The three largest PE additions are {share} of all PE additions, a usual share this close to expiry. <br> The three largest PE additions are {share} of all PE additions, more spread out than usual this close to expiry. <br> The three largest PE additions are {share} of all PE additions. |
| Limit always stated | A share of additions says nothing about their size. |
| Tests beyond the standard set | last 15 minutes of 24 Dec 2026 is MOSTLY_CLOSING; 9 and 10 strikes; ties |

### OI_TOP_ADDITIONS_001

**Strikes that added most** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | change per shown strike and side; the price |
| Formula and source | largest rises; share = rise ÷ all rises on that side |
| Required data | one rise |
| Thresholds and their origin | smaller additions are not worth a name, except the largest [choice] (`oi_named_pct`) |
| Conditions and result classes | NAMED_1; NAMED_2; NAMED_3; NONE |
| Supporting evidence | strike, change, share, distance from the price |
| Contradictory evidence | falls larger than rises on that side |
| Missing data | no rise: silent, and OI_UNWINDING_001 speaks |
| Evidence grade | A; one lower while counts are running |
| Sentence | The largest {side} addition is at {k1} ({v1} shares). <br> The largest {side} additions are at {k1} ({v1} shares) and {k2} ({v2}). <br> The largest {side} additions are at {k1} ({v1} shares), {k2} ({v2}) and {k3} ({v3}). |
| Limit always stated | The largest addition is not the largest total. |
| Tests beyond the standard set | ties; one strike; a strike at the price |

### OI_UNWINDING_001

**Positions closed** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | falls per shown strike and side |
| Formula and source | closed = Σ falls; closed % = closed ÷ open interest at the start |
| Required data | start and end |
| Thresholds and their origin | smaller amounts are in the evidence of the net change [choice] (`oi_closed_pct`); or when more was closed than added [def] |
| Conditions and result classes | NOTABLE_1; NOTABLE_2; MINOR; NONE |
| Supporting evidence | closed, share of the start, strikes |
| Contradictory evidence | additions on the same side |
| Missing data | nothing open at the start: silent. Silent on expiry day, when every position ends |
| Evidence grade | A; one lower while counts are running |
| Sentence | {side} positions of {closed} shares were closed ({pct} of the starting count), most at {k1}{where}. <br> {side} positions of {closed} shares were closed ({pct} of the starting count), most at {k1} and {k2}{where}. |
| Limit always stated | Strikes can lose positions while the side as a whole gains. |
| Tests beyond the standard set | 4.9% and 5%; falls equal to rises; expiry day |

### OI_ATM_PROXIMITY_001

**How close to the price the additions are** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | rises per shown strike; the strike at the money |
| Formula and source | near share = rises within two strikes of the strike at the money ÷ all rises |
| Required data | rises larger than falls; at least 10 strikes and 4 rises |
| Thresholds and their origin | two strikes each side [choice]; quarters of the symbol's own past closes equally far from expiry, worked out on the day (fno/analysis/usual.py). Used only once the day is over [measured] (`oi_history_days`); the app's own minimum in fno/analysis/history.py [app] (`oi_past_days`) |
| Conditions and result classes | NEAR_THE_PRICE; USUAL; AWAY_FROM_THE_PRICE; NO_HISTORY |
| Supporting evidence | near share, the strikes counted, the usual range |
| Contradictory evidence | a price that moved in the window, since near is measured at its end |
| Missing data | silent |
| Evidence grade | B; one lower while counts are running |
| Sentence | {near} of {side} additions are within two strikes of {atm}, the strike at the money, more than usual this close to expiry. <br> {near} of {side} additions are within two strikes of {atm}, the strike at the money, a usual share this close to expiry. <br> {near} of {side} additions are within two strikes of {atm}, the strike at the money, less than usual this close to expiry. <br> {near} of {side} additions are within two strikes of {atm}, the strike at the money. |
| Limit always stated | The distance between strikes differs between symbols, so this share cannot be compared across them. |
| Tests beyond the standard set | price between two strikes; strike at the money outside the range |

### OI_STRIKE_POSITION_001

**Additions above and below the price** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | rises per shown strike and side; the price at the end |
| Formula and source | share of CE rises above the price; share of PE rises below it |
| Required data | rises on both sides; strikes shown on both sides of the price |
| Thresholds and their origin | three quarters is mostly [choice] (`oi_mostly_pct`) |
| Conditions and result classes | USUAL_SHAPE; BOTH_SIDES |
| Supporting evidence | both shares |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A; one lower while counts are running |
| Sentence | {share_above} of CE additions are above the price and {share_below} of PE additions are below it, where most trading usually is. <br> {share_above} of CE additions are above the price and {share_below} of PE additions are below it. |
| Limit always stated | Options away from the price trade most, so this shape is common. It is context, not a sign of direction. |
| Tests beyond the standard set | a strike equal to the price counts in neither share; 74.9% and 75% |

### OI_WINDOW_COMPARE_001

**Short window against long window** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | net change in the short window and since the previous close, to the same end |
| Formula and source | compare the signs |
| Required data | figures within the day |
| Thresholds and their origin | as OI_NET_CHANGE_001, on both windows [choice] (`oi_little_pct`); the last part of the day, when no start is chosen [choice] (`oi_short_minutes`) |
| Conditions and result classes | REVERSED_FELL; REVERSED_ROSE; SAME_ROSE; SAME_FELL; QUIET_ROSE; QUIET_FELL; NOT_AVAILABLE |
| Supporting evidence | both changes and both windows |
| Contradictory evidence | positions closed near the end of a day |
| Missing data | daily figures only: silent |
| Evidence grade | B; one lower while counts are running |
| Sentence | {side} open interest rose {day_pct} since the previous close, but fell {pct} {short}. <br> {side} open interest fell {day_pct} since the previous close, but rose {pct} {short}. <br> {side} open interest also rose since the previous close, by {day_pct}. <br> {side} open interest also fell since the previous close, by {day_pct}. <br> All sentences are in `registry.py`. |
| Limit always stated | Many positions are closed near the end of a day, so a late fall is common. |
| Tests beyond the standard set | 24 Dec 2026; minutes stored from 12:54; window equal to the day |

### OI_DOMINANT_STRIKE_SHIFT_001

**Has the largest strike moved** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Open interest, OI change |
| Metric inputs | the strike with most open interest on each side at both ends |
| Formula and source | compare the two strikes; lead = first less second ÷ first |
| Required data | all strikes at both ends |
| Thresholds and their origin | stops flicker between strikes that are nearly equal [choice] (`oi_lead_pct`) |
| Conditions and result classes | MOVED_UP; MOVED_DOWN; SAME; TOO_CLOSE |
| Supporting evidence | both strikes at both ends |
| Contradictory evidence | the price moving the same way |
| Missing data | silent |
| Evidence grade | B; one lower while counts are running |
| Sentence | The strike with the most {side} open interest moved up, from {old_strike} to {new_strike}. <br> The strike with the most {side} open interest moved down, from {old_strike} to {new_strike}. |
| Limit always stated | A move often only follows the price. |
| Tests beyond the standard set | lead of 4.9% and 5%; tie; a strike first listed in the window |

### OI_LARGEST_TOTAL_001

**Strikes with the most open interest** · version 1 · **built 24 December 2026** · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Open interest, OI change |
| Metric inputs | open interest of every strike of the chosen expiries |
| Formula and source | largest per side; distance from the price |
| Required data | open interest on both sides |
| Thresholds and their origin | none |
| Conditions and result classes | BELOW_AND_ABOVE; SAME_STRIKE; INVERTED |
| Supporting evidence | both strikes, both counts, their lead over the next strike |
| Contradictory evidence | a small lead over the next strike |
| Missing data | silent |
| Evidence grade | A; one lower while counts are running |
| Sentence | The most CE open interest is at {ce_strike} and the most PE open interest at {pe_strike}. Traders often watch these strikes. <br> The most open interest of both CE and PE is at {strike}. Traders often watch this strike. <br> The most CE open interest is at {ce_strike} and the most PE open interest is above it, at {pe_strike}. |
| Limit always stated | Often watched does not mean they hold. In our stored closes, expiry fell between these two strikes no more often than between equal distances the other way round. |
| Tests beyond the standard set | same strike on both sides; PE strike above the CE one; tie |

### OI_TOTAL_CONCENTRATION_001

**How concentrated all open interest is** · version 1 · **built 24 December 2026** · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Open interest |
| Metric inputs | open interest of every strike of one expiry |
| Formula and source | share of the three largest strikes in the side's total |
| Required data | one expiry; 15 strikes with open interest |
| Thresholds and their origin | quarters of the symbol's own past closes equally far from expiry, worked out on the day (fno/analysis/usual.py). Used only once the day is over [measured] (`oi_history_days`); the app's own minimum in fno/analysis/history.py [app] (`oi_past_days`); with fewer strikes the share is high by itself [choice] (`oi_total_strikes`) |
| Conditions and result classes | CONCENTRATED; USUAL; SPREAD_OUT; NO_HISTORY |
| Supporting evidence | the three strikes, their shares, the usual range |
| Contradictory evidence | round strikes, which always hold more |
| Missing data | more than one expiry or too few strikes: not given, and the page says why |
| Evidence grade | B; one lower while counts are running |
| Sentence | Three strikes hold {share} of all {side} open interest, more than usual this close to expiry. <br> Three strikes hold {share} of all {side} open interest, a usual share this close to expiry. <br> Three strikes hold {share} of all {side} open interest, less than usual this close to expiry. <br> Three strikes hold {share} of all {side} open interest. |
| Limit always stated | Says how open interest is spread, not how much there is. |
| Tests beyond the standard set | one expiry and two; 14 and 15 strikes |

### OI_PCR_LEVEL_001

**Put-call ratio against its own past** · version 1 · **built 24 December 2026** · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Open interest, OI change, Option OI over time |
| Metric inputs | PE and CE open interest over the page's own strikes and expiries |
| Formula and source | PE ÷ CE; place among past closes equally far from expiry |
| Required data | CE open interest; 60 past closes for the place |
| Thresholds and their origin | quarters of the symbol's own past closes equally far from expiry, worked out on the day (fno/analysis/usual.py). Used only once the day is over [measured] (`oi_history_days`); the app's own minimum in fno/analysis/history.py [app] (`oi_past_days`) |
| Conditions and result classes | LOW; USUAL; HIGH; NO_HISTORY |
| Supporting evidence | ratio, both sides, middle half of past closes |
| Contradictory evidence | the ratio of only the strikes shown can be quite different |
| Missing data | no CE open interest: silent. No past: the ratio without a place |
| Evidence grade | B; one lower while counts are running |
| Sentence | The put-call ratio {over} is {pcr}, in the lowest quarter of past closes this close to expiry. <br> The put-call ratio {over} is {pcr}, in the middle half of past closes this close to expiry. <br> The put-call ratio {over} is {pcr}, in the highest quarter of past closes this close to expiry. <br> The put-call ratio {over} is {pcr}. |
| Limit always stated | Traders read a high ratio both ways, so no direction is given. |
| Tests beyond the standard set | no CE open interest; 59 and 60 closes; two expiries |

### OI_PCR_CHANGE_001

**Change in the put-call ratio** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Open interest, OI change, Option OI over time |
| Metric inputs | PE and CE open interest of the same contracts at both ends |
| Formula and source | end − start; the side whose own change moved it more |
| Required data | both sides at both ends |
| Thresholds and their origin | about the smallest change its two decimals show clearly [choice] (`pcr_little`) |
| Conditions and result classes | ROSE_PE_ROSE; ROSE_CE_FELL; FELL_CE_ROSE; FELL_PE_FELL; LITTLE_CHANGED |
| Supporting evidence | both ratios, both sides' changes |
| Contradictory evidence | an expiry that ended inside the window |
| Missing data | silent |
| Evidence grade | A; one lower while counts are running |
| Sentence | The put-call ratio rose from {pcr_start} to {pcr_end}, mainly because PE open interest rose. <br> The put-call ratio rose from {pcr_start} to {pcr_end}, mainly because CE open interest fell. <br> The put-call ratio fell from {pcr_start} to {pcr_end}, mainly because CE open interest rose. <br> The put-call ratio fell from {pcr_start} to {pcr_end}, mainly because PE open interest fell. <br> All sentences are in `registry.py`. |
| Limit always stated | The ratio can fall while PE positions are being added. |
| Tests beyond the standard set | both sides up; each side as the cause; 0.019 and 0.02 |

### OI_PRICE_CONTEXT_001

**Open interest change beside the price move** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › OI change |
| Metric inputs | SH_PRICE_WINDOW_001 and OI_SIDE_BALANCE_001 of the same window |
| Formula and source | the two classes looked up in a fixed table |
| Required data | both findings |
| Thresholds and their origin | those of the two rules [app] |
| Conditions and result classes | PRICE_ROSE_CE_ADDED; PRICE_ROSE_PE_ADDED; PRICE_ROSE_OI_FELL; PRICE_FELL_CE_ADDED; PRICE_FELL_PE_ADDED; PRICE_FELL_OI_FELL; INCONCLUSIVE |
| Supporting evidence | price change and both net changes |
| Contradictory evidence | option prices and volatility, which this does not look at |
| Missing data | silent when the price changed little, or the sides moved apart or evenly |
| Evidence grade | C |
| Sentence | While {ctx.instrument} rose {price_pct}, open interest rose mainly on the CE side. <br> While {ctx.instrument} rose {price_pct}, open interest rose mainly on the PE side. <br> While {ctx.instrument} rose {price_pct}, open interest fell on both sides. <br> While {ctx.instrument} fell {price_pct}, open interest rose mainly on the CE side. <br> All sentences are in `registry.py`. |
| Limit always stated | Two things that happened together. It does not show who bought or who sold, or what comes next. |
| Tests beyond the standard set | every pair in the table; price little changed; sides moved apart |

### OI_STRIKE_PATTERN_001

**One option's price and open interest together** · version 1 · **built 24 December 2026** · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Open interest |
| Metric inputs | price and open interest of the option with the largest change on each side, since the previous close |
| Formula and source | history.buildup (fno/analysis/history.py), with the size limits it lacks |
| Required data | previous close and open interest of the same option; a recent trade |
| Thresholds and their origin | the screener's limit for futures, extended to options by choice [app] (`pattern_price_pct`); the screener's limit for futures, extended to options by choice [app] (`pattern_oi_pct`) |
| Conditions and result classes | OI_UP_PRICE_UP; OI_UP_PRICE_DOWN; OI_DOWN_PRICE_UP; OI_DOWN_PRICE_DOWN; TOO_SMALL |
| Supporting evidence | both prices and both counts |
| Contradictory evidence | time and falling volatility, which lower an option's price without any selling |
| Missing data | too small or an old last trade: silent |
| Evidence grade | C |
| Sentence | In the {strike} {side}, open interest rose {oi_change} while its price rose {price_change}. The app calls this {label} in this option. <br> In the {strike} {side}, open interest rose {oi_change} while its price fell {price_change}. The app calls this {label} in this option. <br> In the {strike} {side}, open interest fell {oi_change} while its price rose {price_change}. The app calls this {label} in this option. <br> In the {strike} {side}, open interest fell {oi_change} while its price fell {price_change}. The app calls this {label} in this option. |
| Limit always stated | The name is the usual reading, for this option only. In a PE, a long build-up leans against the index. |
| Tests beyond the standard set | under each limit; old last trade; no previous count |

### OI_FUTURES_ACTION_001

**Futures open interest beside the price** · version 1 · **built 24 December 2026** · group 1 already calculated · shared rule

| Field | |
|---|---|
| Page | F&O › Open interest › Futures OI over time |
| Metric inputs | the symbol's price change and the open interest change of the ticked months, against the day before |
| Formula and source | screener.action (fno/analysis/screener.py), on the page's own price and months |
| Required data | the same contracts on both days |
| Thresholds and their origin | MIN_MOVE in fno/analysis/screener.py [app] (`pattern_price_pct`); MIN_OI_MOVE in fno/analysis/screener.py [app] (`pattern_oi_pct`); positions move to the next month from five sessions before a monthly expiry (ROLLOVER in fno/web/explain.py) [measured] |
| Conditions and result classes | LONG_BUILD_UP; SHORT_COVERING; SHORT_BUILD_UP; LONG_UNWINDING; TOO_SMALL |
| Supporting evidence | both changes and the months used |
| Contradictory evidence | the days before a monthly expiry, when positions move to the next month; the grade is then lower |
| Missing data | expiry days, and those days when one month alone is ticked: not read, and the page says why |
| Evidence grade | B; one lower while counts are running |
| Sentence | On {day}, {ctx.instrument} rose {price} and futures open interest rose {oi}. The usual name for this is {label}. <br> On {day}, {ctx.instrument} rose {price} and futures open interest fell {oi}. The usual name for this is {label}. <br> On {day}, {ctx.instrument} fell {price} and futures open interest rose {oi}. The usual name for this is {label}. <br> On {day}, {ctx.instrument} fell {price} and futures open interest fell {oi}. The usual name for this is {label}. <br> All sentences are in `registry.py`. |
| Limit always stated | A name for a pattern, not proof of who traded. |
| Tests beyond the standard set | 0.99% and 1%; monthly expiry day; week before a monthly expiry |

### OI_STRIKE_LINES_001

**Chosen strikes over time** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Multi-strike OI |
| Metric inputs | open interest of each ticked line at its first and last point of the period |
| Formula and source | last − first in shares; the largest rise and the largest fall |
| Required data | something open at the first point |
| Thresholds and their origin | smaller changes are in the evidence [choice] (`oi_line_pct`); from ten times its start no percentage is given, because the line began almost empty [choice] |
| Conditions and result classes | BOTH_WAYS; GREW_MOST; SHRANK_MOST; LITTLE_CHANGED; ONE_ROSE; ONE_FELL; ONE_LITTLE |
| Supporting evidence | every line with its change, counts and first time |
| Contradictory evidence | a strike first listed inside the period |
| Missing data | a line with nothing open at its start is left out and named |
| Evidence grade | A; one lower while counts are running |
| Sentence | Of the lines ticked, {grew} grew most, by {up} shares ({up_by}), and {shrank} shrank most, by {down} ({down_by}). <br> Of the lines ticked, {grew} grew most, by {up} shares ({up_by}). None shrank much. <br> Of the lines ticked, {shrank} shrank most, by {down} shares ({down_by}). None grew much. <br> Open interest of the lines ticked changed little. <br> All sentences are in `registry.py`. |
| Limit always stated | Most active on this page means most traded, not most open. |
| Tests beyond the standard set | one line; 4.9% and 5%; a strike first listed in the period |

### OI_OVER_TIME_001

**Option open interest over days** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Option OI over time |
| Metric inputs | daily CE and PE totals of the chosen expiries |
| Formula and source | last total; place among past closes equally far from expiry |
| Required data | 60 past closes for the place |
| Thresholds and their origin | quarters of the symbol's own past closes equally far from expiry, worked out on the day (fno/analysis/usual.py). Used only once the day is over [measured] (`oi_history_days`); the app's own minimum in fno/analysis/history.py [app] (`oi_past_days`) |
| Conditions and result classes | HIGHER_THAN_USUAL; USUAL; LOWER_THAN_USUAL; NO_HISTORY |
| Supporting evidence | last total, middle half of past closes |
| Contradictory evidence | totals drop after every expiry |
| Missing data | no past: the total without a place |
| Evidence grade | B; one lower while counts are running |
| Sentence | {side} open interest is {total} shares, higher than usual {when}. <br> {side} open interest is {total} shares, usual {when}. <br> {side} open interest is {total} shares, lower than usual {when}. <br> {side} open interest is {total} shares at the end of the period. |
| Limit always stated | Totals drop after every expiry, so they are never compared with the day before. |
| Tests beyond the standard set | expiry day; 59 and 60 closes; expiries chosen by date |

### OI_FUTURES_OVER_TIME_001

**Futures readings over days** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest › Futures OI over time |
| Metric inputs | price and futures open interest change of each day in the period, same contracts |
| Formula and source | OI_FUTURES_ACTION_001 on each day; count per class |
| Required data | 20 days with open interest by month |
| Thresholds and their origin | as OI_FUTURES_ACTION_001. The page's own colours have no minimum size [app] (`pattern_price_pct`); as OI_FUTURES_ACTION_001 [app] (`pattern_oi_pct`); about a month of sessions [choice] (`oi_span_days`); one or two days are not a pattern [choice] (`oi_span_read`); half or more of the readable days is mostly [def] |
| Conditions and result classes | MOSTLY_LONG_BUILD_UP; MOSTLY_SHORT_COVERING; MOSTLY_SHORT_BUILD_UP; MOSTLY_LONG_UNWINDING; MIXED; FEW_READABLE; NONE_READABLE |
| Supporting evidence | count per class, days too small to read |
| Contradictory evidence | days near a monthly expiry |
| Missing data | days without open interest by month are left out and named |
| Evidence grade | B; one lower while counts are running |
| Sentence | On {readable} of {days} days both changes were large enough to read. The most common was {label}, {count} times. <br> On {readable} of {days} days both changes were large enough to read. No pattern made up half of them. <br> Only {readable} of {days} days had both changes large enough to read. <br> On none of the {days} days were both changes large enough to read. |
| Limit always stated | Past days only. It does not carry forward. |
| Tests beyond the standard set | all days too small; a monthly expiry inside the period; 19 and 20 days |

### OI_VIX_CONTEXT_001

**India VIX beside the window** · version 1 · **built 24 December 2026** · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Open interest; Live charts |
| Metric inputs | India VIX at both ends; its past year of closes |
| Formula and source | change in points; place = share of past closes that were lower |
| Required data | both readings; 60 closes for the place |
| Thresholds and their origin | smaller changes happen most days [choice] (`vix_little`); the app's own minimum in fno/analysis/history.py [app] (`vix_past_days`); quarters of its own past year, worked out on the day [measured] |
| Conditions and result classes | ROSE_LOW; ROSE_USUAL; ROSE_HIGH; ROSE; FELL_LOW; FELL_USUAL; FELL_HIGH; FELL; LITTLE_CHANGED_LOW; LITTLE_CHANGED_USUAL; LITTLE_CHANGED_HIGH; LITTLE_CHANGED |
| Supporting evidence | both readings, its place in the year |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A; one lower while counts are running |
| Sentence | India VIX rose from {start} to {end}, in the lowest quarter of its past year. <br> India VIX fell from {start} to {end}, in the lowest quarter of its past year. <br> India VIX changed little, {start} to {end}, in the lowest quarter of its past year. <br> All sentences are in `registry.py`. |
| Limit always stated | India VIX is worked out from NIFTY options, so it is shown only for NIFTY. |
| Tests beyond the standard set | BANKNIFTY is silent; missing minutes |


## A2. Technical analysis and chart

One stock at a time, on completed candles unless a rule says otherwise.

### TA_RSI_STATE_001

**RSI level and direction** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › RSI; chart |
| Metric inputs | RSI 14 now and three candles ago; class from `mtf_scan` |
| Formula and source | `technical/mtf/rsi.py:107` |
| Required data | 40 completed candles |
| Thresholds and their origin | 30, 40, 60, 70; direction needs 1 point over 3 candles [app]. 30 and 70 are Wilder's levels [def] |
| Conditions and result classes | the app's zones (Overbought, Strong, Neutral, Weak, Oversold) with Rising, Falling or Flat |
| Supporting evidence | value now, value three candles ago, candle date |
| Contradictory evidence | TA_DIVERGENCE_001; another timeframe in the opposite zone |
| Missing data | INSUFFICIENT_DATA is said as "too few candles" |
| Evidence grade | A |
| Sentence | RSI is {rsi} on the {timeframe} chart, {zone_word} and {direction_word} (it was {rsi_before} three candles ago). |
| Limit always stated | a high RSI does not mean a fall is due, nor a low one a rise |
| Tests beyond the standard set | 59.9 and 60, 0.9 and 1.0 point of change, and RSI falling from 62 to 57, which the app labels "Approaching 60 again" (the summary must say it is falling) |

### TA_RSI_TF_AGREEMENT_001

**RSI across timeframes** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › RSI; chart › Timeframes |
| Metric inputs | `bullish_tf` per timeframe |
| Formula and source | count of timeframes at 50 or more, not falling, with no bearish class |
| Required data | at least four timeframes read |
| Thresholds and their origin | AGREE when all but one point the same way [choice] |
| Conditions and result classes | AGREE_UP; AGREE_DOWN; SPLIT; TOO_FEW |
| Supporting evidence | list of timeframes on each side |
| Contradictory evidence | the timeframes that differ, by name |
| Missing data | unread timeframes are named (stocks outside the Nifty 500 have no intraday scan) |
| Evidence grade | B |
| Sentence | RSI points up on {up_count} of {read_count} timeframes. {differing} differ. |
| Limit always stated | the timeframes overlap: a weekly candle contains the daily ones. They are not separate votes |
| Tests beyond the standard set | four and three timeframes, intraday missing |

### TA_DIVERGENCE_001

**RSI divergence** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › RSI; chart |
| Metric inputs | two price pivots and the RSI at each |
| Formula and source | `technical/divergence/engine.py` |
| Required data | pivots 3 candles each side, 5 to 60 candles apart, the last within 10 |
| Thresholds and their origin | RSI difference 1.0, price difference 0.1%; bullish needs RSI 40 or less at the pivot, bearish 60 or more [app] |
| Conditions and result classes | REGULAR_BULLISH; REGULAR_BEARISH; HIDDEN_BULLISH; NONE |
| Supporting evidence | both dates, both prices, both RSI values, age in candles |
| Contradictory evidence | a trend still strong on the higher timeframe |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Price made a {price_word} low while RSI made a {rsi_word} low ({date_1} and {date_2}). |
| Limit always stated | "confirmed" in the app means three candles have passed since the pivot, not that price has turned. Hidden bearish divergence is never detected, so its absence says nothing |
| Tests beyond the standard set | each type, pivots 4 and 5 candles apart, age 10 and 11 |

### TA_MACD_CROSS_001

**MACD crosses** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › MACD; chart |
| Metric inputs | MACD, signal line, candles since the last cross |
| Formula and source | `technical/mtf/macd.py:113`, 12/26/9 |
| Required data | 60 completed candles |
| Thresholds and their origin | a cross is fresh for 3 candles [app] |
| Conditions and result classes | BULLISH_CROSS or BEARISH_CROSS, above or below zero; ZERO_CROSS_UP; ZERO_CROSS_DOWN; NO_FRESH_CROSS |
| Supporting evidence | both values, candles since the cross |
| Contradictory evidence | TA_MACD_HISTOGRAM_001 shrinking after the cross |
| Missing data | too few candles |
| Evidence grade | A |
| Sentence | MACD crossed {above_below} its signal line {ago} candles ago, {zero_word} zero. |
| Limit always stated | crosses are frequent in a sideways market. The app stores no success rate for them |
| Tests beyond the standard set | cross on the last candle (0 candles ago must not read as missing), 3 and 4 candles ago |

### TA_MACD_HISTOGRAM_001

**MACD momentum** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › MACD; chart |
| Metric inputs | histogram and its run of rising or falling candles |
| Formula and source | `technical/mtf/macd.py:28` |
| Required data | 60 completed candles |
| Thresholds and their origin | 8 rising candles is "extended" [app] |
| Conditions and result classes | STRENGTHENING_UP; FADING_UP; STRENGTHENING_DOWN; FADING_DOWN |
| Supporting evidence | sign, run length, MACD as % of price |
| Contradictory evidence | MACD below zero while the app's label is "Strong bullish" |
| Missing data | too few candles |
| Evidence grade | A |
| Sentence | The MACD histogram is {sign_word} and has been {growing_word} for {run} candles. |
| Limit always stated | the raw value is in rupees and is never compared between stocks |
| Tests beyond the standard set | histogram positive with MACD below zero, run of 7 and 8 |

### TA_BB_POSITION_001

**Where price sits in the Bollinger Bands** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Bollinger; chart |
| Metric inputs | %B, direction of the middle band |
| Formula and source | `technical/bollinger/engine.py`, 20 candles, 2 standard deviations |
| Required data | 20 completed candles |
| Thresholds and their origin | 0, 0.5, 0.8, 1.0; extended at 1.2 [app] |
| Conditions and result classes | BELOW_LOWER; LOWER_HALF; UPPER_HALF; NEAR_UPPER; ABOVE_UPPER; EXTENDED |
| Supporting evidence | %B, close, all three bands |
| Contradictory evidence | volume below average |
| Missing data | too few candles |
| Evidence grade | A |
| Sentence | The close is {position_word}, and the middle band is {direction_word}. |
| Limit always stated | closing outside a band does not by itself mean a reversal or a continuation |
| Tests beyond the standard set | %B at each limit |

### TA_BB_WIDTH_001

**Contraction and expansion** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Bollinger; chart |
| Metric inputs | bandwidth percentile over 120 candles; change over 5 and 10 candles |
| Formula and source | `technical/bollinger/classify.py` |
| Required data | 40 candles |
| Thresholds and their origin | squeeze at 20 or below; expanding at +10% over 5 candles; material at +20% [app] |
| Conditions and result classes | SQUEEZE; BUILDING; EXPANDING; NORMAL |
| Supporting evidence | percentile, both changes |
| Contradictory evidence | none |
| Missing data | under 40 candles: "limited history" |
| Evidence grade | A |
| Sentence | The bands are narrower than {narrower_share} of the last 120 candles. |
| Limit always stated | a squeeze does not say which way price will leave it |
| Tests beyond the standard set | percentile 20 and 21, 39 and 40 candles |

### TA_BB_BREAKOUT_001

**Close outside the bands** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Bollinger; chart |
| Metric inputs | class and detail from `bb_scan`; relative volume |
| Formula and source | `technical/bollinger/classify.py:67` |
| Required data | 20 completed candles |
| Thresholds and their origin | relative volume 1.5; squeeze within 10 candles [app] |
| Conditions and result classes | BREAKOUT_CONFIRMED; BREAKOUT_DEVELOPING; BREAKDOWN; NONE |
| Supporting evidence | which of the two tests was met: a second close outside, or volume |
| Contradictory evidence | volume under average; the higher timeframe pointing down |
| Missing data | volume missing: only the second-close test is used, and this is said |
| Evidence grade | B |
| Sentence | Price closed {above_below} the band. The app counts it as {status_word} because {test_met}. |
| Limit always stated | "confirmed" can rest on one close with high volume |
| Tests beyond the standard set | volume 1.49 and 1.5, second close, breakdown |

### TA_VOLUME_RATIO_001

**Volume against its average** · version 1 · group 1 already calculated · shared rule

| Field | |
|---|---|
| Page | every technical page; chart |
| Metric inputs | volume of the candle; average of the 20 before it |
| Formula and source | ratio; within the day the same time on earlier days |
| Required data | 20 earlier candles |
| Thresholds and their origin | 1.0 and 1.5 [app] |
| Conditions and result classes | LOW; NORMAL; HIGH |
| Supporting evidence | ratio and candle date |
| Contradictory evidence | a day still open, when the ratio is of part of a day |
| Missing data | silent |
| Evidence grade | A; C while the session is open |
| Sentence | Volume was {ratio} times its 20-candle average. |
| Limit always stated | volume has no direction |
| Tests beyond the standard set | open session, zero average, a split day |

### TA_MA_POSITION_001

**Price against its averages** · version 1 · group 2 from stored data · shared rule

| Field | |
|---|---|
| Page | chart; Technical signals; stock pages |
| Metric inputs | close; 20-, 50- and 200-day averages; direction of each over 5 days |
| Formula and source | distance % to each; order of the averages |
| Required data | 200 closes for the long one |
| Thresholds and their origin | AT_AVERAGE within 0.5% [choice] |
| Conditions and result classes | ABOVE_ALL; BELOW_ALL; BETWEEN; TOO_FEW |
| Supporting evidence | three distances and three directions |
| Contradictory evidence | long average falling while price is above it |
| Missing data | averages without enough history are named and left out |
| Evidence grade | A |
| Sentence | The close is {position_word} its 20-, 50- and 200-day averages. |
| Limit always stated | the chart's Timeframes panel uses exponential averages and the screeners simple ones, so the two can differ on one stock. The type is always named |
| Tests beyond the standard set | 199 and 200 closes, distance 0.5% |

### TA_RANGE_BREAK_001

**Breaks of a level** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Opportunities; chart |
| Metric inputs | resistance state and distance from `technical/opportunities/structure.py` |
| Formula and source | as stored |
| Required data | a zone of swing highs |
| Thresholds and their origin | break needs a close 0.5% above the zone; confirmed at 2 closes above or 1.5 times volume; failed under 0.99 of the zone [app] |
| Conditions and result classes | BELOW; APPROACHING; DEVELOPING; CONFIRMED; RETEST; FAILED |
| Supporting evidence | zone price, date and volume of the break, closes above it |
| Contradictory evidence | volume under average; a failed state |
| Missing data | no zone: silent |
| Evidence grade | B |
| Sentence | Price closed above a level near {zone} on {break_date}, and has {closes_above} closes above it. |
| Limit always stated | the level comes from past swing highs. It is not a promise that price will stop there. The app's own test found no list of setups with a proven success rate |
| Tests beyond the standard set | break on the last session (0 sessions ago must count), 1.004 and 1.005 times the zone |

### TA_MTF_AGREEMENT_001

**Trend and momentum across timeframes** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › Timeframes |
| Metric inputs | `agreement` from `technical/chart/mtf_matrix.py:43` |
| Formula and source | as stored: seven timeframes, completed candles |
| Required data | 30 candles per timeframe |
| Thresholds and their origin | trend up is close above EMA20 above EMA50; momentum up is RSI over 50 with a rising histogram [app] |
| Conditions and result classes | AGREE_UP; AGREE_DOWN; SPLIT |
| Supporting evidence | counts and the rows that differ |
| Contradictory evidence | higher timeframes against lower ones |
| Missing data | timeframes under 30 candles are named |
| Evidence grade | B |
| Sentence | Trend points up on {up_count} of {read_count} timeframes. The longer ones point {long_word}. |
| Limit always stated | overlapping timeframes are not separate votes |
| Tests beyond the standard set | monthly missing, long and short in opposite directions |

### TA_CONFLUENCE_PARTS_001

**What a confluence score is made of** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › RSI, MACD, Bollinger (one stock) |
| Metric inputs | score, parts and penalties from `bb_confluence.detail` or `mtf_confluence.detail` |
| Formula and source | contribution = part score × weight; largest and smallest |
| Required data | stored parts |
| Thresholds and their origin | strong 75, developing 55 [app] |
| Conditions and result classes | STRONG; DEVELOPING; WEAK |
| Supporting evidence | largest part, weakest part, each penalty |
| Contradictory evidence | penalties for extension or a bearish higher timeframe |
| Missing data | missing parts are re-weighted by the app; the coverage is stated |
| Evidence grade | B |
| Sentence | The score of {score} comes mostly from {best_part}. {weak_part} adds least, and {penalty} takes points off. |
| Limit always stated | the Bollinger, RSI and MACD scores use different parts, so 80 on one is not 80 on another |
| Tests beyond the standard set | all parts present, one missing, two penalties |

### CH_RANGE_MOVE_001

**What happened in the visible range** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › main chart; chart › AI range |
| Metric inputs | numbered facts from `technical/chart/ai_range.py:38` |
| Formula and source | as built today: move, high and low with dates, three largest rises and falls, volume against the 50 candles before |
| Required data | two candles |
| Thresholds and their origin | none |
| Conditions and result classes | facts, no class |
| Supporting evidence | each fact's own source and date |
| Contradictory evidence | none |
| Missing data | an empty range gives no summary |
| Evidence grade | A |
| Sentence | Over {window} price went from {start_price} to {end_price}. The high was {high} on {high_date} and the low {low} on {low_date}. |
| Limit always stated | news and filings in the range are listed by date. They are never given as the cause |
| Tests beyond the standard set | replay (candles after the replay time must not be read), an index with no intraday data |

### CH_SECTOR_RS_001

**Stock against its sector and the market** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › Sector and peers |
| Metric inputs | quadrant, RS-Ratio, RS-Momentum, peer rank from `technical/chart/sector.py:212` |
| Formula and source | as stored |
| Required data | 5 peers with 64 closes |
| Thresholds and their origin | 100 on both axes [app] |
| Conditions and result classes | LEADING; WEAKENING; LAGGING; IMPROVING; TOO_FEW_PEERS |
| Supporting evidence | both values, benchmark, rank n of m |
| Contradictory evidence | quadrant against the sector and against the Nifty 500 differ |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Against {benchmark} the stock is {quadrant_word}, and it ranks {rank} of {peers} by three-month return. |
| Limit always stated | some sectors use the closest index rather than their own. The index is always named |
| Tests beyond the standard set | 4 and 5 peers, closest-index case |

### CH_PATTERN_STATUS_001

**Candlestick and chart patterns** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › Patterns |
| Metric inputs | pattern, rule, status, prior trend, volume from `technical/chart/patterns/` |
| Formula and source | as stored |
| Required data | 60 candles for chart patterns |
| Thresholds and their origin | volume 1.2 times the average; confirmation within 3 candles [app] |
| Conditions and result classes | CONFIRMED; FAILED; PENDING; UNCONFIRMED; FORMING |
| Supporting evidence | pattern name, date, status, the rule's text |
| Contradictory evidence | a later pattern in the opposite direction |
| Missing data | silent |
| Evidence grade | C |
| Sentence | A {pattern} formed on {date}. By the app's rule it is {status_word}. |
| Limit always stated | the app has no success rate for any pattern, so none may be implied |
| Tests beyond the standard set | each status, pattern outside the visible range |

### CH_DIAL_001

**Counts of averages and oscillators** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › Technicals screen |
| Metric inputs | 15 averages and 11 oscillators from `technical/chart/screens.py:16` |
| Formula and source | lean = (up − down) ÷ total, today worked out in the browser |
| Required data | the reading of each |
| Thresholds and their origin | 0.1 and 0.5 [app] |
| Conditions and result classes | the five words the page shows |
| Supporting evidence | counts up, down and neutral |
| Contradictory evidence | oscillators and averages leaning opposite ways |
| Missing data | silent |
| Evidence grade | C |
| Sentence | {up} of {total} readings lean up and {down} lean down on the {timeframe} chart. |
| Limit always stated | many of the 26 are near copies of each other, so the count is not 26 opinions. This page also uses the candle still forming |
| Tests beyond the standard set | lean of 0.1 and 0.5, open session flag |

### CH_SEASONAL_001

**Months in past years** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › Seasonals screen |
| Metric inputs | monthly returns, up to 10 years |
| Formula and source | average, years up of years read |
| Required data | 5 years |
| Thresholds and their origin | TOO_FEW under 5 [choice] |
| Conditions and result classes | MOSTLY_UP; MOSTLY_DOWN; MIXED; TOO_FEW |
| Supporting evidence | years up, years read, best, worst |
| Contradictory evidence | one year that makes the average |
| Missing data | TOO_FEW |
| Evidence grade | C |
| Sentence | In {years} years, {month} rose {up_years} times. |
| Limit always stated | at most ten cases with no test behind them. It is history, not a forecast |
| Tests beyond the standard set | current part-month left out, 4 and 5 years |

### CH_VOLATILITY_GAP_001

**Implied against actual volatility** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | chart › Volatility screen |
| Metric inputs | ATM IV; 20- and 60-day actual volatility |
| Formula and source | IV − actual, with actual on √252 |
| Required data | 20 daily returns |
| Thresholds and their origin | under 0.5 point is "about the same" [app, `VolBars` in the F&O overview] |
| Conditions and result classes | IV_ABOVE; IV_BELOW; ABOUT_THE_SAME; NOT_READY |
| Supporting evidence | both figures and their dates |
| Contradictory evidence | results or an event before the expiry |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Option prices imply {iv} a year against {actual} seen over the last 20 sessions. |
| Limit always stated | None. The screen uses √252 since 24 Dec 2026 (it was √365). Not built: the stock's Volatility screen has no Explain button |
| Tests beyond the standard set | both conventions, 19 and 20 returns |

### CH_PLAN_CHECK_001

**Checks on a planned trade** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › Plan a trade |
| Metric inputs | results of `planChecks` in `frontend/src/pages/technical/chart/panels/plan.ts` |
| Formula and source | as the page shows them |
| Required data | entry and stop typed by the user |
| Thresholds and their origin | stop above 12% or under 0.5%; position over 25% of capital; results within 21 days [app] |
| Conditions and result classes | the page's own warnings |
| Supporting evidence | each check's text |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A |
| Sentence | fixed text only. This rule never goes to the AI |
| Limit always stated | capital, quantity and prices typed here are private |
| Tests beyond the standard set | payload to the AI is empty for this page |

### CH_STRATEGY_TEST_001

**Strategy tester result** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | chart › Strategy tester |
| Metric inputs | closed trades, share profitable, profit factor, drawdown, buy and hold result |
| Formula and source | `technical/chart/studies_w6.py:177` |
| Required data | closed trades |
| Thresholds and their origin | fewer than 20 trades is TOO_FEW [app, as the F&O backtest] |
| Conditions and result classes | AHEAD_OF_HOLDING; BEHIND_HOLDING; TOO_FEW |
| Supporting evidence | each figure, first and last date |
| Contradictory evidence | the result of simply holding |
| Missing data | silent |
| Evidence grade | C |
| Sentence | Over {trades} closed trades the rules returned {result} against {hold_result} for holding. |
| Limit always stated | no costs are included and the result depends on how many candles are loaded |
| Tests beyond the standard set | 19 and 20 trades, an open trade at the end |

### EW_COUNT_001

**Elliott count, zone and failure price** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Elliott; chart › Elliott panel |
| Metric inputs | setup, direction, state, zone, number of Fibonacci relations, invalidation price |
| Formula and source | stored by `technical/elliott/scan.py` |
| Required data | a valid count |
| Thresholds and their origin | near is 2 ATR or 3%; turning is 1 ATR [app] |
| Conditions and result classes | FORMING; APPROACHING; TESTING; NEAR_PROJECTION; TURNING; PAST_ZONE; INVALIDATED |
| Supporting evidence | zone, relations, rules passed, invalidation price and distance |
| Contradictory evidence | EW_ALTERNATE_001 |
| Missing data | no count: silent |
| Evidence grade | C |
| Sentence | The app's first count reads {setup_word}. It fails if price passes {invalidation}. |
| Limit always stated | a count is one reading of the chart. The zone is not a target and the fit score is not a probability |
| Tests beyond the standard set | each state, invalidated within 5 candles |

### EW_ALTERNATE_001

**A close second count** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Elliott; chart › Elliott panel |
| Metric inputs | fit of the first count and of the alternate; direction of both |
| Formula and source | as stored |
| Required data | both counts |
| Thresholds and their origin | within 10 points is a close call [app] |
| Conditions and result classes | CLOSE_AND_OPPOSITE; CLOSE_SAME_WAY; CLEAR |
| Supporting evidence | both fits, both directions |
| Contradictory evidence | this rule is itself the contradiction for EW_COUNT_001 |
| Missing data | CLEAR only if an alternate was looked for |
| Evidence grade | C |
| Sentence | A second count scores almost the same and points the {same_other} way. |
| Limit always stated | scores rank counts, they do not measure chance |
| Tests beyond the standard set | 9, 10 and 11 points, opposite directions |

### EW_BASELINE_001

**How often zones held** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Elliott |
| Metric inputs | `held_pct`, `chance_pct` and the note from the stored baseline |
| Formula and source | `routes/technical/elliott.py:250` |
| Required data | the stored baseline |
| Thresholds and their origin | ABOVE_CHANCE or BELOW_CHANCE only when the two differ by more than the sampling error of the count [def] |
| Conditions and result classes | ABOVE_CHANCE; BELOW_CHANCE; NO_CLEAR_DIFFERENCE |
| Supporting evidence | both shares and the number of cases |
| Contradictory evidence | overlapping cases, no delisted stocks |
| Missing data | silent |
| Evidence grade | C |
| Sentence | In the app's own test, zones like this held {held} of the time against {chance} by chance. |
| Limit always stated | cases overlap, so the true error is larger than the simple one |
| Tests beyond the standard set | small count, equal shares |


## A3. Trendline Pressure, stages and technical lists

Built on the stored scans. Every one-stock reason already exists; the list readings are new.

> **As built:** where a rule here and `backend/app/insights/registry*.py` differ in classes or wording, the code is right. The code splits some classes further, for example TL_STATUS_001 says which of its three reasons made a line "early".

### TL_STATUS_001

**Trendline status and why** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure (one stock) |
| Metric inputs | status and `detail.why` |
| Formula and source | `technical/trendlines/engine.py:383` |
| Required data | an active line |
| Thresholds and their origin | live values from the settings table: near 5%, developing 8%, prior advance 20%, quality 40 [app] |
| Conditions and result classes | EARLY; DEVELOPING; PRE_BREAKOUT; BREAKING_OUT; CONFIRMED; EXTENDED; FAILED; INVALIDATED |
| Supporting evidence | the test that set the status, and which PRE_BREAKOUT tests fail |
| Contradictory evidence | TL_MTF_001; Stage 3 or 4 |
| Missing data | no line: "no falling line fits this chart now" |
| Evidence grade | B |
| Sentence | The status is {status_word} because {reason}. |
| Limit always stated | the app's own test found these setups did not clearly beat an ordinary stock |
| Tests beyond the standard set | each status, a changed setting, a candidate line that reads EARLY |

### TL_DISTANCE_001

**Distance from the line** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | `distance_pct`, ATR |
| Formula and source | (line − close) ÷ close; also in ATR |
| Required data | line and close on the same date |
| Thresholds and their origin | 2%, 5%, 8% [app] |
| Conditions and result classes | ABOVE; VERY_CLOSE; NEAR; DEVELOPING; FAR |
| Supporting evidence | close, line value, date |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A |
| Sentence | The close of {close} is {distance} {above_below} the line at {line_value}. |
| Limit always stated | a positive stored distance means the line is above the price |
| Tests beyond the standard set | distance of 0 (must not read as missing), 2%, 5%, 8%, above the line |

### TL_TOUCH_QUALITY_001

**Touches and fit** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | touches, pokes, quality parts, age |
| Formula and source | `technical/trendlines/engine.py:108` |
| Required data | two anchors |
| Thresholds and their origin | a touch is within 0.15 ATR under the line [app] |
| Conditions and result classes | count of touches; quality at or above 40, or below |
| Supporting evidence | dates of touches, line age |
| Contradictory evidence | closes or highs above the line (pokes) |
| Missing data | silent |
| Evidence grade | A |
| Sentence | The line has {touches} touches since {start_date}. {pokes} highs went above it without a close. |
| Limit always stated | a high above the line is a poke, never a touch |
| Tests beyond the standard set | high at 0.15 and 0.16 ATR, two touches only |

### TL_SLOPE_001

**How steep the line is** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | slope of the active line per bar, ATR |
| Formula and source | slope ÷ close per week, in % |
| Required data | the stored line |
| Thresholds and their origin | none: the figure is stated without a word until its spread is measured [pending] |
| Conditions and result classes | value only |
| Supporting evidence | line value at both ends |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A |
| Sentence | The line falls about {slope} a week. |
| Limit always stated | a steep line is not better or worse by itself |
| Tests beyond the standard set | weekly and daily lines on one scale |

### TL_VOLUME_001

**Volume near the line** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | `dried_up`, `accumulating`, `improving`, `volume_ratio` |
| Formula and source | as stored in `trendline_scores` |
| Required data | 20 bars |
| Thresholds and their origin | as set in the trendline settings [app] |
| Conditions and result classes | DRIED_UP; RISING; NEITHER |
| Supporting evidence | the ratio and each flag |
| Contradictory evidence | volume rising on falling bars |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Volume has {volume_word} as price came nearer the line. |
| Limit always stated | "accumulation" here is worked out from price and volume. It does not show who is buying |
| Tests beyond the standard set | both flags, neither |

### TL_TIME_NEAR_001

**Time spent near the line** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | closes and line value per bar since the line began |
| Formula and source | number of the last bars in a row within the near distance |
| Required data | the line's slope and anchor, daily or weekly closes |
| Thresholds and their origin | 5%, the app's near distance [app] |
| Conditions and result classes | value; NEW when `newly_near` |
| Supporting evidence | first bar of the run |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Price has stayed within 5% of the line for {bars} {bar_word}. |
| Limit always stated | the line is redrawn as swings change, so the count is against today's line |
| Tests beyond the standard set | one bar, a run broken by one bar |

### TL_BREAK_001

**A close above the line** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | break date, kind (VOLUME, CLOSE, FAILED), volume, closing position |
| Formula and source | `technical/trendlines/engine.py:383` |
| Required data | a finished bar |
| Thresholds and their origin | volume 1.5 times the 20-bar average, up candle, close in the upper half; one close breaks a line by default [app] |
| Conditions and result classes | CONFIRMED; CLOSE_ONLY; FAILED; NONE |
| Supporting evidence | date, volume ratio, position of the close |
| Contradictory evidence | a later close back under the line |
| Missing data | an unfinished week confirms nothing |
| Evidence grade | B |
| Sentence | Price closed above the line on {break_date}, {volume_word} volume. |
| Limit always stated | breaking a line is common. The app's test did not find better returns after it |
| Tests beyond the standard set | ratio 1.49 and 1.5, week still open |

### TL_INVALIDATED_001

**Lines that no longer hold** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | lifecycle rows of the stock's lines with reasons and dates |
| Formula and source | as stored |
| Required data | line history |
| Thresholds and their origin | 0.5 ATR under the lowest low since the line began [app] |
| Conditions and result classes | INVALIDATED; RETIRED_FAR; RETIRED_STALE; SUPERSEDED |
| Supporting evidence | reason and date |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A |
| Sentence | An earlier line from {start_date} was dropped on {end_date}: {reason}. |
| Limit always stated | line history is rebuilt on every run, so it shows today's view of the past |
| Tests beyond the standard set | each reason |

### TL_NEXT_LINE_001

**The next line above** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | other active or candidate lines above the price |
| Formula and source | the nearest one above the close |
| Required data | more than one line |
| Thresholds and their origin | quality 40 [app] |
| Conditions and result classes | NEXT_ACTIVE; NEXT_CANDIDATE; NONE |
| Supporting evidence | its value, touches, distance |
| Contradictory evidence | none |
| Missing data | "no other falling line above the price" |
| Evidence grade | B |
| Sentence | The next falling line above is at {line_value}, {distance} away, with {touches} touches. |
| Limit always stated | a candidate line has not yet been touched enough to count |
| Tests beyond the standard set | only one line, next line below the price |

### TL_MTF_001

**Weekly against daily** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | status on 1W and on 1D for the stock |
| Formula and source | compare the two statuses by group: waiting, broken, failed |
| Required data | both scans |
| Thresholds and their origin | none |
| Conditions and result classes | SAME; DIFFERENT; ONE_ONLY |
| Supporting evidence | both statuses and distances |
| Contradictory evidence | this is the contradiction for TL_STATUS_001 |
| Missing data | ONE_ONLY names the missing one |
| Evidence grade | B |
| Sentence | The weekly line reads {weekly_word} and the daily line {daily_word}. |
| Limit always stated | they are different lines, so a difference is not an error |
| Tests beyond the standard set | each group pair, one scan missing |

### TL_PRESSURE_PARTS_001

**What the pressure score is made of** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Trendline Pressure |
| Metric inputs | `pressure_parts` |
| Formula and source | part × weight from `technical/trendlines/settings.py:22` |
| Required data | parts |
| Thresholds and their origin | none |
| Conditions and result classes | strongest and weakest part |
| Supporting evidence | each part |
| Contradictory evidence | a missing part, which is re-weighted |
| Missing data | silent |
| Evidence grade | B |
| Sentence | {best_part} adds most to the pressure score of {score}, {weak_part} least. |
| Limit always stated | the app says the score is "not the chance of a breakout", and higher scores have not meant better returns in its test |
| Tests beyond the standard set | part missing, equal parts |

### ST_STAGE_001

**Stage and how long** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Stage Screener (one stock) |
| Metric inputs | stage, sub-stage, weeks, `explanation` |
| Formula and source | `technical/stages/classify.py` |
| Required data | 60 of 100 points of the rules readable |
| Thresholds and their origin | live values from `stage_thresholds` [app] |
| Conditions and result classes | STAGE_1; STAGE_2 with its sub-stage; STAGE_3; STAGE_4; NOT_CLASSED |
| Supporting evidence | the stored explanation, weeks in the stage, distance from the 30-week average |
| Contradictory evidence | ST_CONDITIONS_001 unmet conditions; a pending stage |
| Missing data | the stored reason |
| Evidence grade | B |
| Sentence | The app places this in {stage_word}, week {week}. {explanation} |
| Limit always stated | the app's own test calls the stage a "weak predictor". Stage history is replayed on every run |
| Tests beyond the standard set | each stage, provisional week, changed threshold |

### ST_CONDITIONS_001

**Conditions met and not met** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Stage Screener |
| Metric inputs | supporting, contradicting and not-read conditions |
| Formula and source | weight met ÷ weight read |
| Required data | as ST_STAGE_001 |
| Thresholds and their origin | confidence 50 [app] |
| Conditions and result classes | counts of met, unmet, not read |
| Supporting evidence | names of the heaviest two met |
| Contradictory evidence | names of the heaviest two unmet |
| Missing data | not-read conditions are named |
| Evidence grade | A |
| Sentence | {met} of {read} conditions are met. Not met: {unmet_names}. |
| Limit always stated | the app's "confidence" is the share of conditions met. It is not a chance |
| Tests beyond the standard set | all met, two not read |

### ST_NEXT_001

**Signs of the next stage** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Stage Screener |
| Metric inputs | `next_signal` checks; `pending` |
| Formula and source | `technical/stages/classify.py:243` |
| Required data | five checks |
| Thresholds and their origin | 4 of 5 [app] |
| Conditions and result classes | NEXT_SHOWING; PENDING; NONE |
| Supporting evidence | checks passed |
| Contradictory evidence | checks not passed |
| Missing data | silent |
| Evidence grade | C |
| Sentence | {passed} of 5 checks for {next_stage} are met. |
| Limit always stated | a possible change, not an expected one |
| Tests beyond the standard set | 3 and 4 checks, pending for one week |

### ST_RS_001

**Relative strength level and direction** · version 1 · group 1 already calculated · shared rule

| Field | |
|---|---|
| Page | Stage Screener; Combined Score; CANSLIM |
| Metric inputs | Mansfield value against the Nifty 500 and its change |
| Formula and source | as stored in `stage_scores` |
| Required data | 52 weeks |
| Thresholds and their origin | zero [app] |
| Conditions and result classes | ABOVE_RISING; ABOVE_FALLING; BELOW_RISING; BELOW_FALLING |
| Supporting evidence | value and change |
| Contradictory evidence | the Combined Score's own strength figure, which uses the Nifty 50 |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Relative strength is {above_below} its one-year average and {direction_word}. |
| Limit always stated | level and direction are two facts. Both are said |
| Tests beyond the standard set | four quadrants, 51 weeks |

### OPP_LISTS_001

**Which technical lists are fullest** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Opportunities |
| Metric inputs | `qualifying` per list, `n_families` per stock, market condition |
| Formula and source | rank lists by qualifying count; count stocks in 3 or more families |
| Required data | the stored build |
| Thresholds and their origin | 3 families, the app's own setting [app] |
| Conditions and result classes | LISTS_RANKED; EMPTY |
| Supporting evidence | counts, settings that differ from the default |
| Contradictory evidence | market condition weakening |
| Missing data | "delayed" is said when the app marks it |
| Evidence grade | A |
| Sentence | {list_1} and {list_2} hold the most stocks today. {multi_count} stocks appear in three or more families. |
| Limit always stated | no list has a measured success rate except the Elliott baseline. A list score is not comparable between lists |
| Tests beyond the standard set | changed settings, `items` longer than `qualifying` |

### OPP_STOCK_001

**Why one stock is on a list** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Technical › Opportunities (detail) |
| Metric inputs | `why`, `pending`, `invalidation` |
| Formula and source | as stored |
| Required data | the stock on at least one list |
| Thresholds and their origin | none |
| Conditions and result classes | reasons, waiting items, failure level |
| Supporting evidence | the stored sentences |
| Contradictory evidence | `pending` items |
| Missing data | silent |
| Evidence grade | B |
| Sentence | {stored_reason} Still waiting for: {pending}. |
| Limit always stated | a list is a filter, not a view on the stock |
| Tests beyond the standard set | stock on two lists, no pending items |

### TV_ROWS_001

**Rows from TradingView's screener** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | Technical › TradingView |
| Metric inputs | rows and filters sent by the browser |
| Formula and source | row count, sector split, median of the sorted column |
| Required data | rows on screen |
| Thresholds and their origin | 20 rows [app] |
| Conditions and result classes | SUMMARY; TOO_FEW |
| Supporting evidence | count and filters |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | C |
| Sentence | fixed text only: {rows} rows match {filter_count} filters. |
| Limit always stated | the one page whose figures come from outside the app and exist only in the browser. They are never checked against the app's own data |
| Tests beyond the standard set | 19 and 20 rows, no filters |


## A4. Fundamental analysis and industry ratios

Order of authority for any limit: lender exemption, then the industry's own rule, then the finance-arm sentence, then the general rule. The summary names the ratio and the limit it used.

> **As built:** the code is right where it differs from the tables below (`backend/app/insights/registry_fa.py`). The main differences: FA_SCORE_PARTS_001 names the strongest and the weakest part by their score, not by weight; FA_REVENUE_GROWTH_001 and FA_PROFIT_VS_REVENUE_001 read Screener's yearly statements on every page and never mix two sources; FA_RETURNS_001 has a second limit, a quarter of the average; FA_GUIDANCE_001 repeats a target only when its figure is in the words spoken; analysts' estimates are not summarised.

### FA_REVENUE_GROWTH_001

**Revenue growth** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Overview, Financials; chart › Financials |
| Metric inputs | 3-, 5- and 10-year revenue CAGR; latest year's growth |
| Formula and source | `fundamental/calculations/engine.py:71`; compare latest year with the 3-year rate |
| Required data | positive first and last values; the real number of years used |
| Thresholds and their origin | FASTER or SLOWER at 5 points, the band the business trend uses in `fundamental/framework/trend.py` [app] |
| Conditions and result classes | GROWING_FASTER; GROWING_SLOWER; STEADY; SHRINKING; NOT_COMPUTED |
| Supporting evidence | both rates and the years they cover |
| Contradictory evidence | one-off years, mergers and demergers |
| Missing data | "not computed" with the reason (a loss or a missing year) |
| Evidence grade | A |
| Sentence | Revenue grew {cagr} a year over {years} years and {latest} in the last one. |
| Limit always stated | with less history the app quietly uses a shorter span under the "3Y" name. The real span is always stated |
| Tests beyond the standard set | 2 years of data under a 3Y label, negative start, lender (uses income, not sales) |

### FA_PROFIT_VS_REVENUE_001

**Profit growth against revenue growth** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Financials, P&L Intelligence |
| Metric inputs | profit and revenue CAGR over the same years |
| Formula and source | difference in points |
| Required data | both rates on one span |
| Thresholds and their origin | 1 point either way counts as the same [app, the margin band in `fundamental/calculations/pl_intelligence/margin_trends.py`] |
| Conditions and result classes | PROFIT_FASTER; PROFIT_SLOWER; SAME; NOT_COMPUTED |
| Supporting evidence | both rates |
| Contradictory evidence | other income share; tax rate change |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Profit grew {profit_cagr} a year against {revenue_cagr} for revenue over the same {years} years. |
| Limit always stated | growth out of a loss has no meaning as a percentage and is not given |
| Tests beyond the standard set | loss to profit, difference of 0.9 and 1.0 point |

### FA_MARGIN_DIRECTION_001

**Direction of margins** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › P&L Intelligence, Overview; chart › Financials |
| Metric inputs | operating and net margin over the last 4 fiscal years |
| Formula and source | `fundamental/calculations/pl_intelligence/margin_trends.py:17` |
| Required data | 4 years |
| Thresholds and their origin | 1.0 point band; volatile at 3.0 points of standard deviation [app] |
| Conditions and result classes | EXPANSION; COMPRESSION; STABLE; VOLATILE |
| Supporting evidence | first and last margin with years |
| Contradictory evidence | the latest four quarters moving the other way (FA_QUARTER_001) |
| Missing data | silent |
| Evidence grade | A |
| Sentence | {margin_name} went from {from_margin} to {to_margin} between {from_year} and {to_year}. |
| Limit always stated | the app holds three different "trend" readings for margins. This rule uses the 4-year one and says its window. Gross margin direction is never given: the page borrows another ratio's arrow for it |
| Tests beyond the standard set | 3 years, lender (operating margin left out), change of exactly 1.0 point |

### FA_RETURNS_001

**Return on capital** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Overview, Financials, Balance Sheet |
| Metric inputs | ROCE as Screener prints it; 5-year average |
| Formula and source | latest − 5-year average |
| Required data | `fundamental/calculations/screener_roce.py` |
| Thresholds and their origin | 3 points either way [choice] |
| Conditions and result classes | ABOVE_ITS_AVERAGE; BELOW_ITS_AVERAGE; NEAR_ITS_AVERAGE |
| Supporting evidence | both figures and years |
| Contradictory evidence | FA_LEVERAGE_001, when ROE rises only because debt rose |
| Missing data | silent |
| Evidence grade | A |
| Sentence | ROCE is {roce} against a five-year average of {average}. |
| Limit always stated | no general "good" level is given. What is normal depends on the industry, so FA_INDUSTRY_RULES_001 and FA_PEER_POSITION_001 speak to that |
| Tests beyond the standard set | lender (rule silent, FA_LENDER_QUALITY_001 speaks), 4 years only |

### FA_CASH_CONVERSION_001

**Profit turned into cash** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Cash Flow, Financials |
| Metric inputs | operating cash flow; profit before working-capital changes; 3-year operating cash flow and net profit |
| Formula and source | conversion = cash flow ÷ profit before working-capital changes; and 3-year cash flow ÷ net profit |
| Required data | 3 years |
| Thresholds and their origin | 50, 90 and 110% bands [app, `fundamental/calculations/cash_flow_intelligence/conversion.py`]; 3-year cash flow ÷ profit under 50% is a balance-sheet flag [app] |
| Conditions and result classes | STRONG; ADEQUATE; WEAK; NOT_APPLICABLE for lenders and insurers |
| Supporting evidence | each ratio by its full name |
| Contradictory evidence | one weak year inside three strong ones |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Operating cash flow was {conversion} of profit before working-capital changes in {year}, and {three_year} of net profit over three years. |
| Limit always stated | the app uses six different cash-conversion ratios with different limits. The full name is always given |
| Tests beyond the standard set | lender, net profit of zero or less, 49.9 and 50% |

### FA_FCF_PATTERN_001

**Free cash flow over the years** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Cash Flow |
| Metric inputs | sign of free cash flow per year; capital spending ÷ operating cash flow |
| Formula and source | `fundamental/calculations/cash_flow_intelligence/fcf.py:32` |
| Required data | 2 years |
| Thresholds and their origin | as in the module [app] |
| Conditions and result classes | CONSISTENT_POSITIVE; INTERMITTENT; PERSISTENT_NEGATIVE; VOLATILE |
| Supporting evidence | years positive of years read; capital spending share |
| Contradictory evidence | heavy capital spending, which can explain negative years |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Free cash flow was positive in {positive_years} of {years} years. |
| Limit always stated | negative free cash flow while a company builds capacity is not weakness by itself |
| Tests beyond the standard set | lender (silent), one year, all negative |

### FA_CASH_PATTERNS_001

**Cash-flow warnings and patterns** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Cash Flow |
| Metric inputs | flags, patterns and archetype with their evidence sentences |
| Formula and source | `red_flags.py`, `forensic_patterns.py`, `archetype.py` in `fundamental/calculations/cash_flow_intelligence/` |
| Required data | stored analysis inputs |
| Thresholds and their origin | as in the modules [app] |
| Conditions and result classes | the triggered flags and patterns, highest severity first; NONE_TRIGGERED |
| Supporting evidence | the stored evidence sentence |
| Contradictory evidence | archetype CASH_COMPOUNDER beside a flag |
| Missing data | a test without inputs is listed as "not tested" |
| Evidence grade | B |
| Sentence | {evidence_sentence} |
| Limit always stated | these are patterns worth a look. None of them shows manipulation |
| Tests beyond the standard set | none triggered, lender note, a pattern without inputs |

### FA_LEVERAGE_001

**Debt against equity** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Balance Sheet, Financials |
| Metric inputs | debt ÷ equity; net debt; change in borrowings over 1 and 3 fiscal years; finance arm |
| Formula and source | `fundamental/calculations/balance_sheet_intelligence/` |
| Required data | a balance sheet with its date |
| Thresholds and their origin | the industry's own limit from `fundamental/sectors/` when it has one; else 0.75 and 3.0 [app] |
| Conditions and result classes | NET_CASH; WITHIN_LIMIT; ABOVE_LIMIT; FAR_ABOVE_LIMIT; NOT_APPLICABLE for lenders |
| Supporting evidence | ratio, the limit used and where it comes from, balance-sheet date |
| Contradictory evidence | FA_INTEREST_COVER_001; a finance arm, which explains part of the debt |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Debt is {ratio} times equity on the {date} balance sheet, against the {limit_name} limit of {limit}. |
| Limit always stated | the app has six different limits for this ratio. The one used is named |
| Tests beyond the standard set | lender, finance arm, industry limit present and absent, negative equity |

### FA_INTEREST_COVER_001

**Interest cover** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Financials, Risks |
| Metric inputs | (profit before tax + interest) ÷ interest |
| Formula and source | stored metric |
| Required data | interest above zero |
| Thresholds and their origin | 2 times; under 1 time is high severity [app, `fundamental/pipeline/risks_catalysts.py`] |
| Conditions and result classes | UNDER_1; UNDER_2; COVERED; NO_INTEREST; NOT_APPLICABLE for lenders |
| Supporting evidence | the ratio and year |
| Contradictory evidence | large other income in the profit |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Profit before interest and tax covers interest {cover} times. |
| Limit always stated | the arrow the page shows beside this figure belongs to another ratio and is not used |
| Tests beyond the standard set | interest zero, lender, 1.99 and 2.0 |

### FA_WORKING_CAPITAL_001

**Money tied up in the business** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Balance Sheet |
| Metric inputs | receivable, inventory and payable days; cash cycle; change over 1 and 3 years |
| Formula and source | `fundamental/calculations/balance_sheet_intelligence/` |
| Required data | two fiscal year-ends on one basis |
| Thresholds and their origin | 10% change [choice]; WORKING_CAPITAL_STRESS as in the module [app] |
| Conditions and result classes | LONGER; SHORTER; SAME; STRESS; NOT_APPLICABLE |
| Supporting evidence | days at both ends, the item that moved most |
| Contradictory evidence | revenue growing faster than the days |
| Missing data | silent, with the reason when the payables basis changed |
| Evidence grade | B |
| Sentence | The cash cycle went from {from_days} to {to_days} days, mostly because of {item}. |
| Limit always stated | days may mix two sources. The basis note is carried along |
| Tests beyond the standard set | basis changed, lender, inventory-free service company |

### FA_BALANCE_FLAGS_001

**Balance-sheet flags** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Balance Sheet |
| Metric inputs | flags with threshold, actual and evidence |
| Formula and source | `fundamental/calculations/balance_sheet_intelligence/red_flags.py` |
| Required data | stored inputs |
| Thresholds and their origin | as in the module [app] |
| Conditions and result classes | triggered flags; NOT_TESTED list; NONE_TRIGGERED |
| Supporting evidence | the stored evidence sentence |
| Contradictory evidence | none |
| Missing data | five flags can never speak today and are always listed as not tested: WORKING_CAPITAL_DRAG, LIQUIDITY_PRESSURE, RELATED_PARTY_EXPOSURE, CONTINGENT_LIABILITY_RISK, MATURITY_LIQUIDITY_RISK |
| Evidence grade | B |
| Sentence | {evidence_sentence} |
| Limit always stated | "no flag" covers only the tests that could run |
| Tests beyond the standard set | none triggered (the text must name the untested ones), lender |

### FA_INDUSTRY_RULES_001

**The industry's own rules** · version 1 · group 1 already calculated · industry rule

| Field | |
|---|---|
| Page | Full analysis › Sector |
| Metric inputs | triggered rules of the company's industry framework, with the actual figure |
| Formula and source | the condition strings in `fundamental/sectors/` (32 frameworks, 188 rules), actual value read from the stored metrics |
| Required data | framework match other than Generic |
| Thresholds and their origin | each framework's own, for example gross NPA over 5% for a bank, EBITDA per tonne under ₹600 for cement [app] |
| Conditions and result classes | triggered rules; NONE_OF_TESTED; NOT_TESTED list |
| Supporting evidence | title, actual, limit, year |
| Contradictory evidence | FA_PEER_POSITION_001 placing the same ratio well among peers |
| Missing data | a metric that is missing is "not tested", never "fine" |
| Evidence grade | B |
| Sentence | {metric} is {actual}. The app's limit for {industry} is {limit}. |
| Limit always stated | the stored flag does not carry the actual figure, so it has to be looked up again |
| Tests beyond the standard set | one rule per framework family, missing metric, Generic framework |

### FA_PEER_POSITION_001

**A ratio among comparable companies** · version 1 · group 1 already calculated · industry rule

| Field | |
|---|---|
| Page | Full analysis › Sector, Peers; Assumptions › Ratios by industry |
| Metric inputs | ratio, peer median, quartiles, peer count from `fundamental/ratios/context.py` |
| Formula and source | as stored |
| Required data | same business model, accounting basis and year-end |
| Thresholds and their origin | median 4 peers, quartiles 10, tails 20; a position needs 10 peers and a business model a person approved [app] |
| Conditions and result classes | LOWER_THIRD; MIDDLE_THIRD; UPPER_THIRD; MEDIAN_ONLY; TOO_FEW |
| Supporting evidence | ratio, median, number of peers |
| Contradictory evidence | a different year among peers |
| Missing data | TOO_FEW with the count |
| Evidence grade | B |
| Sentence | {ratio_name} is {value} against a median of {median} for {peers} comparable companies. |
| Limit always stated | no business model has been approved yet, so today only MEDIAN_ONLY can appear. The Peers tab itself compares with 6 companies at most |
| Tests beyond the standard set | 3, 4, 9 and 10 peers, model not approved |

### FA_VALUATION_PEERS_001

**Price against earnings and peers** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Peers, Scores, Overview; Quick screener |
| Metric inputs | P/E as Screener gives it, moved with the price; peer aggregate and median P/E; EV/EBITDA; P/B |
| Formula and source | gap to peers in %; `fundamental/calculations/screener_pe.py` |
| Required data | profit above zero; at least 4 peers with a P/E |
| Thresholds and their origin | 20% either way [choice] |
| Conditions and result classes | ABOVE_PEERS; BELOW_PEERS; IN_LINE; NOT_MEANINGFUL |
| Supporting evidence | P/E, peer figure, its kind (total or median), peer count, date |
| Contradictory evidence | higher growth or returns than the peers |
| Missing data | a loss gives NOT_MEANINGFUL, with the reason stored in `pe_note` |
| Evidence grade | B |
| Sentence | The P/E is {pe} against {peer_pe} for {peers} peers taken together. |
| Limit always stated | a lower P/E is not called cheap. The app has two valuation vocabularies (header and framework), so the one used is named |
| Tests beyond the standard set | loss-making company, 3 peers, lender (P/B leads) |

### FA_PE_HISTORY_001

**P/E against its own past** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Scores; chart › Research › Quality |
| Metric inputs | today's P/E and its 3-year range |
| Formula and source | place = share of past readings that were lower, from `/technical/chart/screen/history` |
| Required data | 2 years of readings |
| Thresholds and their origin | lower and upper quarter [def] |
| Conditions and result classes | LOW_FOR_ITSELF; USUAL; HIGH_FOR_ITSELF; NOT_ENOUGH |
| Supporting evidence | place, range, number of readings |
| Contradictory evidence | profit that has changed a lot in the period |
| Missing data | loss years are left out and counted |
| Evidence grade | B |
| Sentence | The P/E is higher than {place} of its readings over {years} years. |
| Limit always stated | a changed business can make its own past a poor guide |
| Tests beyond the standard set | loss years, 23 and 24 months |

### FA_QUARTER_001

**The latest quarter** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Quarterly |
| Metric inputs | sales, profit and margin against the same quarter a year ago; last 4 quarters against the 4 before |
| Formula and source | `fundamental/calculations/quarterly_intelligence/__init__.py` |
| Required data | 5 quarters; 8 for the four-quarter comparison |
| Thresholds and their origin | 1 point for margins [app] |
| Conditions and result classes | UP; DOWN; SAME for each of the three |
| Supporting evidence | quarter, both values |
| Contradictory evidence | FA_MARGIN_DIRECTION_001 pointing the other way over years |
| Missing data | profit from a loss prints as "not meaningful" |
| Evidence grade | A |
| Sentence | In {quarter} sales changed {sales_yoy} and net profit {profit_yoy} from a year earlier. |
| Limit always stated | change from the quarter before is seasonal and is not called a trend |
| Tests beyond the standard set | loss a year ago, lender, 4 quarters only |

### FA_QUARTER_FLAGS_001

**Quarterly flags** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Quarterly |
| Metric inputs | flags with `detail` sentences |
| Formula and source | `fundamental/calculations/quarterly_intelligence/flags.py:10` |
| Required data | as in the module |
| Thresholds and their origin | margin move 3.0 points; other income 25% of profit before tax; tax rate 5 points from its usual level [app] |
| Conditions and result classes | triggered flags; NONE_TRIGGERED |
| Supporting evidence | the stored sentence |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | B |
| Sentence | {detail_sentence} |
| Limit always stated | financial companies get the tax test only |
| Tests beyond the standard set | each flag, lender |

### FA_EARNINGS_MIX_001

**Where profit comes from** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › P&L Intelligence, Quarterly |
| Metric inputs | other income ÷ profit before tax; core revenue share; standalone share of group revenue |
| Formula and source | `earnings_quality.py` and `standalone_consolidated.py` in `fundamental/calculations/pl_intelligence/` |
| Required data | both statements for the group share |
| Thresholds and their origin | core share 0.90 and 0.70; group share 0.30, 0.50 and 0.80; other income 25% [app] |
| Conditions and result classes | MOSTLY_CORE; SOME_OTHER_INCOME; LEANS_ON_OTHER_INCOME |
| Supporting evidence | the shares |
| Contradictory evidence | a one-off gain noted in the deep report |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Other income made up {share} of profit before tax. |
| Limit always stated | one-off items are known only where a deep report exists |
| Tests beyond the standard set | 24.9 and 25%, standalone-only company (says so from `filed_basis`) |

### FA_LENDER_QUALITY_001

**Banks and lenders** · version 1 · group 1 already calculated · industry rule

| Field | |
|---|---|
| Page | Full analysis › Sector, ROE & Valuation (lenders) |
| Metric inputs | ROA, ROE, gross and net NPA, credit cost, capital ratio, low-cost deposits, growth against self-funded growth |
| Formula and source | `fundamental/sectors/banking.py`, `nbfc.py` and `fundamental/calculations/bank_roe_engine.py` |
| Required data | the bank's or lender's own framework |
| Thresholds and their origin | as in the framework, for example gross NPA 3 and 5%, ROA 0.5% for banks and 1.0% for finance companies [app] |
| Conditions and result classes | triggered rules; growth FUNDED_BY_PROFIT or NEEDS_NEW_CAPITAL |
| Supporting evidence | each ratio with its quarter |
| Contradictory evidence | ROE lifted by leverage while ROA is low |
| Missing data | a missing ratio is "not tested" |
| Evidence grade | B |
| Sentence | Return on assets is {roa} and gross NPA {gnpa}. At this payout, profit alone can fund growth of {self_growth} a year. |
| Limit always stated | run-rate ROE is one quarter times four. The 10-year simulation on the page is the user's own scenario and is never summarised as an expectation. Slider values must be sent by the browser |
| Tests beyond the standard set | bank, finance company, insurer (rule silent), one-off quarter |

### FA_SCORE_PARTS_001

**What lifts and lowers the score** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Scores; Quick screener |
| Metric inputs | six component scores and weights; deductions |
| Formula and source | contribution = score × weight, `fundamental/calculations/scoring.py:305` |
| Required data | components that had inputs |
| Thresholds and their origin | none |
| Conditions and result classes | strongest part; weakest part; deductions |
| Supporting evidence | part, score, weight |
| Contradictory evidence | none |
| Missing data | a component of exactly 50 with no inputs is reported as "no data", never as average |
| Evidence grade | B |
| Sentence | {best_part} adds most to the score of {score}, and {weak_part} least. |
| Limit always stated | missing data scores 50 in this app, and a missing P/E shows as FAIR. QS_NEUTRAL_FILL_001 catches both |
| Tests beyond the standard set | component at 50 with and without inputs, lender (cash flow part named properly) |

### FA_PIOTROSKI_001

**Nine yes-or-no checks** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Scores |
| Metric inputs | Piotroski checks passed and available |
| Formula and source | `fundamental/calculations/engine.py:570` |
| Required data | two fiscal years |
| Thresholds and their origin | 7 and 4 of 9, the page's colours [app] |
| Conditions and result classes | MOST_PASSED; SOME_PASSED; FEW_PASSED; NOT_ENOUGH |
| Supporting evidence | names of the failed checks |
| Contradictory evidence | none |
| Missing data | checks without data are not counted as failed |
| Evidence grade | B |
| Sentence | {passed} of {available} checks pass. Not passed: {failed_names}. |
| Limit always stated | made for industrial companies, so it is silent for lenders |
| Tests beyond the standard set | 7 of 7 available, lender |

### FA_MOAT_001

**Signs of a lasting advantage** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Overview |
| Metric inputs | seven tests with evidence |
| Formula and source | `fundamental/calculations/capital_quality.py:59` |
| Required data | 5 testable |
| Thresholds and their origin | as in the module [app] |
| Conditions and result classes | WIDE; SOME; LITTLE; NOT_ENOUGH |
| Supporting evidence | evidence of passed tests |
| Contradictory evidence | evidence of failed tests |
| Missing data | under 5 testable: silent |
| Evidence grade | C |
| Sentence | {passed} of {tested} tests for a lasting advantage pass: {names}. |
| Limit always stated | based on past figures only. Lenders are left out |
| Tests beyond the standard set | 4 and 5 testable |

### FA_RISKS_001

**Risks and past improvements** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Risks & Catalysts; Deep Report |
| Metric inputs | stored risk and catalyst sentences; deep report risk register |
| Formula and source | `fundamental/pipeline/risks_catalysts.py:28`, `fundamental/bie/editorial.py:40` |
| Required data | stored analysis |
| Thresholds and their origin | as in the modules [app] |
| Conditions and result classes | items by severity; NONE_LISTED |
| Supporting evidence | the stored sentence |
| Contradictory evidence | none |
| Missing data | "no risk was listed" plus what was not tested |
| Evidence grade | B |
| Sentence | {risk_sentence} |
| Limit always stated | "Catalyst" here means a past improvement, not a coming event. An empty list does not mean low risk |
| Tests beyond the standard set | same risk from two sources (said once), empty list |

### FA_CHANGE_LOG_001

**What changed since the last analysis** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Overview |
| Metric inputs | change-log sentences |
| Formula and source | `reporting/change_log.py:33` |
| Required data | two analyses |
| Thresholds and their origin | 1 point for scores, 3% for metrics [app] |
| Conditions and result classes | CHANGES; NO_CHANGES; FIRST_ANALYSIS; METHOD_CHANGED |
| Supporting evidence | the stored sentences |
| Contradictory evidence | a method change between the two |
| Missing data | FIRST_ANALYSIS |
| Evidence grade | A |
| Sentence | Since {previous_date}: {change_sentence} |
| Limit always stated | a risk that disappeared may only have lost its data |
| Tests beyond the standard set | method changed, one analysis only |

### FA_GUIDANCE_001

**What management said** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Concall |
| Metric inputs | guidance with period and quote; changes since the last call |
| Formula and source | `fundamental/interpretation/concall_report_data.py:123` |
| Required data | a transcript; two for changes |
| Thresholds and their origin | none |
| Conditions and result classes | RAISED; LOWERED; REPEATED; NEW; NO_TRANSCRIPT |
| Supporting evidence | figure, period, quote |
| Contradictory evidence | a later quarter that already differs |
| Missing data | NO_TRANSCRIPT. Only 71 transcripts are stored for about 2,600 companies [measured 24 Dec 2026] |
| Evidence grade | B |
| Sentence | On {topic}, management said {figure} for {period}. |
| Limit always stated | whether guidance was later met is not measured in the app |
| Tests beyond the standard set | one transcript, topic dropped in the second call |

### FA_OWNERSHIP_001

**Who holds the shares** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Full analysis › Overview, Editorial Report; chart › Research |
| Metric inputs | promoter, foreign and domestic institution holding per quarter |
| Formula and source | change in points over 1 and 4 quarters |
| Required data | two quarters |
| Thresholds and their origin | 1 point [choice] |
| Conditions and result classes | ROSE; FELL; SAME for each holder group |
| Supporting evidence | both quarters |
| Contradictory evidence | a share issue or split between them |
| Missing data | silent |
| Evidence grade | A |
| Sentence | {holder} holding went from {from_share} to {to_share} between {from_quarter} and {to_quarter}. |
| Limit always stated | promoter holding is Screener's figure. The reason for a change is not known |
| Tests beyond the standard set | new issue in the period, one quarter only |

### FA_RESULTS_HISTORY_001

**How the share moved on past results days** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Calendar |
| Metric inputs | median move against the Nifty and count ahead, last 12 results days |
| Formula and source | `fundamental/results/reaction.py:83` |
| Required data | 4 results days |
| Thresholds and their origin | TOO_FEW under 4 [app] |
| Conditions and result classes | counts and median; TOO_FEW |
| Supporting evidence | number of results days, next date and whether it is confirmed |
| Contradictory evidence | none |
| Missing data | TOO_FEW |
| Evidence grade | C |
| Sentence | On its last {count} results days the share beat the Nifty {ahead} times. The next date is {next_date} ({confirmed_word}). |
| Limit always stated | says nothing about the next results. The odds model on the page is left out of the summary |
| Tests beyond the standard set | 3 and 4 days, estimated date |

### FA_COMPANY_KPI_001

**The company's own measures** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Company KPIs |
| Metric inputs | measure, period, value, unit from the company's filing |
| Formula and source | change from the earlier period of the same kind |
| Required data | two periods of the same measure and unit |
| Thresholds and their origin | none |
| Conditions and result classes | CHANGED with both values; SINGLE_VALUE |
| Supporting evidence | values, periods, source page |
| Contradictory evidence | a changed definition noted in the filing |
| Missing data | silent |
| Evidence grade | B |
| Sentence | {measure} was {value} in {period} against {earlier_value} in {earlier_period}. |
| Limit always stated | definitions are the company's own and are not compared between companies |
| Tests beyond the standard set | unit changed, half-year against full year |

### FA_DEEP_VALUES_001

**Spread between valuation methods** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › Deep Report; Assumptions › Report estimates |
| Metric inputs | values per share by three methods; assumptions the user changed |
| Formula and source | highest ÷ lowest; count of changed assumptions |
| Required data | a built deep report |
| Thresholds and their origin | 1.5 and 2 times [app, `fundamental/bie/editorial.py`] |
| Conditions and result classes | CLOSE; WIDE; VERY_WIDE; NOT_BUILT |
| Supporting evidence | the three values and scenario |
| Contradictory evidence | a method marked `skipped` |
| Missing data | NOT_BUILT. The summary never starts a build |
| Evidence grade | C |
| Sentence | The three methods give {low_value} to {high_value} a share, a spread of {spread} times. |
| Limit always stated | these are model outputs. They are never called fair value, and never compared with the price as "under" or "over" valued |
| Tests beyond the standard set | one method skipped, changed assumption, not built (no build started) |

### FA_NEWS_COUNT_001

**News in the period** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Full analysis › News; chart › News, Filings |
| Metric inputs | count of stories and filings, latest date, kind of filing |
| Formula and source | counts |
| Required data | none |
| Thresholds and their origin | none |
| Conditions and result classes | COUNT; NONE |
| Supporting evidence | dates and filing kinds |
| Contradictory evidence | none |
| Missing data | "no stories stored" |
| Evidence grade | A |
| Sentence | fixed text only: {count} stories and {filings} filings since {since}. |
| Limit always stated | headlines are outside text. They never go to the AI and are never given as a cause |
| Tests beyond the standard set | headline containing an instruction (must not reach the payload) |


## A5. Combined Score, Quick Screener, CANSLIM and the stock drawer

The app's class names such as "High Priority" or "Avoid" are shown as the app's labels, in quotation marks, and never as advice.

> **As built:** the code is right where it differs from the tables below (`backend/app/insights/registry_scores.py`, `rules/scores.py`). The main differences: CS_CLASS_001 is split, with the warnings in CS_WARNINGS_001; CN_LIST_001 leaves out the letters the page filters on; GL_DATES_001 names readings a week or more apart.

### CS_CLASS_001

**Research class and why** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Combined Score (one stock) |
| Metric inputs | classification, `why`, warnings |
| Formula and source | `convergence/score.py:68` |
| Required data | Quality and a combined number |
| Thresholds and their origin | live values from `convergence_settings` [app] |
| Conditions and result classes | the app's seven classes |
| Supporting evidence | the stored `why` |
| Contradictory evidence | warnings; CS_CONFIDENCE_001 Low |
| Missing data | "Not Rated" with its reason |
| Evidence grade | B |
| Sentence | The app's research class is "{class_name}": {why}. |
| Limit always stated | a class sorts stocks for research. The one test on record covers four weeks and its own document calls it "not evidence" |
| Tests beyond the standard set | each class, changed settings |

### CS_GATES_001

**Gates passed and failed** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Combined Score (one stock) |
| Metric inputs | `high_gates` |
| Formula and source | count passed; list failed |
| Required data | the one-stock reading |
| Thresholds and their origin | ten gates with live values [app] |
| Conditions and result classes | n of 10 |
| Supporting evidence | passed gates |
| Contradictory evidence | failed gates |
| Missing data | a gate with no data counts as failed in the app and is named as "no data" here |
| Evidence grade | A |
| Sentence | {passed} of 10 gates pass. Not passed: {failed_names}. |
| Limit always stated | a stock in Early Stage 2 can never pass all ten, by design |
| Tests beyond the standard set | missing reward-to-risk, ten of ten |

### CS_DRIVERS_001

**What the combined number is made of** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Combined Score (one stock) |
| Metric inputs | five scores and weights; share of weight with data |
| Formula and source | score × weight ÷ weight carried, `convergence/score.py:36` |
| Required data | 70% of the weight [app] |
| Thresholds and their origin | none |
| Conditions and result classes | strongest; weakest; missing |
| Supporting evidence | each score |
| Contradictory evidence | none |
| Missing data | missing dimensions are named |
| Evidence grade | A |
| Sentence | {best_dimension} adds most to the {combined}, and {weak_dimension} least. |
| Limit always stated | closeness to the 52-week high counts in three of the five parts, so they are not independent |
| Tests beyond the standard set | one dimension missing, weights changed |

### CS_CONFIDENCE_001

**Data behind the class** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Combined Score |
| Metric inputs | confidence label and notes |
| Formula and source | `convergence/score.py:45` |
| Required data | none |
| Thresholds and their origin | 80 and 60 [app] |
| Conditions and result classes | HIGH; MEDIUM; LOW |
| Supporting evidence | the notes |
| Contradictory evidence | none |
| Missing data | not applicable |
| Evidence grade | A |
| Sentence | The data behind this reading is {label_word}: {notes}. |
| Limit always stated | it measures how complete the data is. It is not a chance of being right |
| Tests beyond the standard set | each deduction |

### CS_REWARD_RISK_001

**Distance to the levels above and below** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Combined Score (one stock) |
| Metric inputs | target, invalidation, ratio and the basis of each |
| Formula and source | `convergence/risk_reward.py` |
| Required data | both levels |
| Thresholds and their origin | 1, 1.5 and 2 [app] |
| Conditions and result classes | POOR; FAIR; GOOD; NOT_COMPUTED |
| Supporting evidence | both levels with their basis |
| Contradictory evidence | Stage 4, where a far average makes the ratio look high |
| Missing data | silent |
| Evidence grade | C |
| Sentence | The chart level above is {upside} away ({upside_basis}) and the one below {downside} ({downside_basis}). |
| Limit always stated | the code calls this "a rule of thumb from chart levels, not a forecast". The word "target" is not used in the summary |
| Tests beyond the standard set | Stage 4 stock, level from a daily low |

### CS_QUALITY_CHANGE_001

**Quality over the past year** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Combined Score; Full analysis › Stock Quality |
| Metric inputs | quality now, 6 and 12 months ago |
| Formula and source | `fundamental/framework/momentum.py` |
| Required data | an earlier reading |
| Thresholds and their origin | 5 points over 12 months, 3 over 6 [app] |
| Conditions and result classes | IMPROVING; DECLINING; STEADY; NOT_ENOUGH |
| Supporting evidence | both values |
| Contradictory evidence | earlier values rebuilt afterwards (`reconstructed`) |
| Missing data | silent |
| Evidence grade | B, C when rebuilt |
| Sentence | Quality went from {then} to {now} over {months} months. |
| Limit always stated | rebuilt values are said to be rebuilt |
| Tests beyond the standard set | rebuilt value, exactly +5 |

### CS_CHANGE_001

**Change of class** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Combined Score (one stock) |
| Metric inputs | the last two rows of `convergence_history` with the same method version |
| Formula and source | compare the classes and find the dimension that moved most |
| Required data | two rows |
| Thresholds and their origin | none |
| Conditions and result classes | CHANGED; SAME; NO_HISTORY; METHOD_CHANGED |
| Supporting evidence | dates, both classes, largest move |
| Contradictory evidence | settings changed between the two |
| Missing data | NO_HISTORY (rows begin on 31 Oct 2026) |
| Evidence grade | A |
| Sentence | The class changed from "{old_class}" to "{new_class}" on {date}. {dimension} moved most. |
| Limit always stated | about 90 to 260 of 2,600 stocks change class on a normal day [measured], so one change is ordinary |
| Tests beyond the standard set | method changed, one row |

### QS_RED_FLAGS_001

**Warnings on a quick score** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Quick screener |
| Metric inputs | `red_flags[]` |
| Formula and source | `fundamental/calculations/scoring.py:836` |
| Required data | scored row |
| Thresholds and their origin | as in the module, with its lender versions [app] |
| Conditions and result classes | flags; NONE_TRIGGERED |
| Supporting evidence | the stored sentences |
| Contradictory evidence | none |
| Missing data | scores with no data are listed |
| Evidence grade | B |
| Sentence | {flag_sentence} |
| Limit always stated | quick scores are approximate. Full analysis replaces them where it exists |
| Tests beyond the standard set | bank, finance company, none |

### QS_NEUTRAL_FILL_001

**Neutral scores that mean "no data"** · version 1 · group 3 new logic · shared rule

| Field | |
|---|---|
| Page | Quick screener; Full analysis › Scores; Combined Score |
| Metric inputs | component scores and whether their inputs exist |
| Formula and source | a score of 50 with no input is NO_DATA; valuation FAIR with no P/E, EV/EBITDA or P/B is NO_DATA |
| Required data | the inputs of each component |
| Thresholds and their origin | none |
| Conditions and result classes | NO_DATA list; NONE |
| Supporting evidence | names of the components |
| Contradictory evidence | none |
| Missing data | not applicable |
| Evidence grade | A |
| Sentence | {names} have no data. The app shows them as neutral. |
| Limit always stated | this is a wording guard. It changes no score |
| Tests beyond the standard set | real 50, filled 50, loss-making company marked FAIR |

### CN_LETTERS_001

**CANSLIM letters** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | CANSLIM |
| Metric inputs | letter scores and `detail[letter].text` |
| Formula and source | `canslim/score.py:33` |
| Required data | 4 letters |
| Thresholds and their origin | 70 for a pass [app] |
| Conditions and result classes | PASSED list; FAILED list; MISSING list |
| Supporting evidence | the stored text of each letter |
| Contradictory evidence | none |
| Missing data | missing letters named; a missing side of institutional holding counts as 0 in the app and is said |
| Evidence grade | B |
| Sentence | {passed_letters} pass and {failed_letters} do not. |
| Limit always stated | the letter I is a level of holding, not buying. The letter S is volume with no direction |
| Tests beyond the standard set | 4 letters only, missing domestic holding |

### CN_MARKET_001

**The market letter** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | CANSLIM |
| Metric inputs | `market.text`, `market.view`, date |
| Formula and source | Nifty 50 against its 50- and 200-day averages |
| Required data | 200 closes |
| Thresholds and their origin | as in the module [app] |
| Conditions and result classes | the module's four views |
| Supporting evidence | close and both averages |
| Contradictory evidence | MS_CONDITION_001, which uses the Nifty 500 |
| Missing data | silent |
| Evidence grade | A |
| Sentence | The Nifty 50 is {position_word} its 50- and 200-day averages as of {date}. |
| Limit always stated | the page's own phrase "hold back from new buying" is advice and is not repeated |
| Tests beyond the standard set | each view |

### GL_SECTIONS_001

**One stock across the app** · version 1 · group 1 already calculated · shared rule

| Field | |
|---|---|
| Page | stock drawer; Full analysis › Overview; chart › Research |
| Metric inputs | sections of `glance.py` |
| Formula and source | list readings with their dates; declared disagreeing pairs through SH_CONFLICT_001 |
| Required data | two sections |
| Thresholds and their origin | none |
| Conditions and result classes | READINGS; DISAGREE; ONE_SECTION |
| Supporting evidence | each reading and date |
| Contradictory evidence | pairs that disagree |
| Missing data | missing sections named |
| Evidence grade | B |
| Sentence | {section_a} reads {reading_a} and {section_b} reads {reading_b}. |
| Limit always stated | no count of "how many agree" is ever given. Stage and quality feed several of the scores, so they are not separate votes. The decision word (Hold, Replace and so on) is left out |
| Tests beyond the standard set | failed section, dates a month apart |

### EX_UNIVERSE_001

**What the industry table holds** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Full analysis landing (Explore) |
| Metric inputs | stocks passing the filters, market cap, industry |
| Formula and source | count; largest industries; share of the largest company; count without a market cap |
| Required data | filters from the browser |
| Thresholds and their origin | none |
| Conditions and result classes | SUMMARY |
| Supporting evidence | counts |
| Contradictory evidence | none |
| Missing data | companies with no market cap are counted apart |
| Evidence grade | A |
| Sentence | {stocks} companies in {industries} industries. {top_company_share} of the group's value sits in its largest company. |
| Limit always stated | nothing here measures performance or value. The page's average market cap counts a missing one as zero, so it is not quoted |
| Tests beyond the standard set | missing market caps, one company |

### AS_OVERRIDES_001

**Assumptions you changed** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Assumptions › Report estimates |
| Metric inputs | active overrides with reasons; average value before and after; ranking |
| Formula and source | count and difference |
| Required data | a built deep report |
| Thresholds and their origin | none |
| Conditions and result classes | CHANGED; NONE_CHANGED; NOT_BUILT |
| Supporting evidence | names, old and new values |
| Contradictory evidence | none |
| Missing data | ranking not run: no "most sensitive" sentence |
| Evidence grade | A |
| Sentence | {count} assumptions differ from the app's own. Together they move the average value by {change}. |
| Limit always stated | typed reasons are private text and do not go to the AI |
| Tests beyond the standard set | none changed, ranking missing |


## A6. Portfolio

> **As built:** the code is right where it differs from the tables below (`backend/app/insights/registry_portfolio.py`, `rules/portfolio.py`, `backend/app/portfolio/explain.py`). The main differences: PF_CONCENTRATION_001 and PF_DRAWDOWN_001 have wordings of their own when one stock is chosen; PF_CONTRIBUTION_001 needs seven holdings on a side, because three of six are half in any case; PF_TODAY_001 says how much of the value has a price without a date; PF_DATA_GAPS_001 lowers what comes from trades, not what comes from the broker's holdings.

These rules read private data. They use fixed sentences only, written by the app, with nothing sent to Groq. See LLM_INPUT_OUTPUT_CONTRACT.md, section 8.

### PF_DATA_GAPS_001

**Is the trade record complete** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | every trade-based Portfolio page; Tradebook; Reconciliation; Anomalies |
| Metric inputs | `missing_trade_days`, open exceptions, sales without a cost |
| Formula and source | counts |
| Required data | tradebook status |
| Thresholds and their origin | none |
| Conditions and result classes | COMPLETE; GAPS |
| Supporting evidence | missing days, exceptions by kind |
| Contradictory evidence | none |
| Missing data | not applicable |
| Evidence grade | A |
| Sentence | {missing_days} trading days and {exceptions} items are still open, so trade figures may be off. |
| Limit always stated | runs first. With GAPS, every trade-based finding drops one grade |
| Tests beyond the standard set | no gaps, one missing day, uncosted sale |

### PF_CONCENTRATION_001

**Weight of the largest holdings** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Portfolio › Holdings, Overview, Holding Analytics, Heatmap |
| Metric inputs | market value per symbol, all accounts added together |
| Formula and source | largest weight; top 5 and top 10; sum of squared weights |
| Required data | a price for each holding |
| Thresholds and their origin | the user's own limit for one stock, default 10% [app, `portfolio/analysis.py:33`] |
| Conditions and result classes | ABOVE_LIMIT; WITHIN_LIMIT |
| Supporting evidence | weight, limit |
| Contradictory evidence | none |
| Missing data | unpriced holdings are counted and left out of the weights |
| Evidence grade | A |
| Sentence | The largest holding is {weight} of the shares held, and the top five are {top5}. |
| Limit always stated | covers shares and ETFs held at brokers. Funds, cash and foreign shares are separate. The Review page checks each account's row on its own, so it can miss a stock held in two |
| Tests beyond the standard set | same stock in two accounts, unpriced holding |

### PF_SECTOR_001

**Weight by sector** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Allocation, Holding Analytics, Overview |
| Metric inputs | value per sector |
| Formula and source | share; difference from the limit |
| Required data | sector per holding |
| Thresholds and their origin | the user's limit, default 25% [app] |
| Conditions and result classes | ABOVE_LIMIT; WITHIN_LIMIT; UNCLASSIFIED_LARGE |
| Supporting evidence | share, limit, number of holdings |
| Contradictory evidence | none |
| Missing data | holdings without a sector are shown as their own line |
| Evidence grade | A |
| Sentence | {sector} is {share} of equity, against a limit of {limit}. |
| Limit always stated | limits may be the app's defaults, so the text says "the limit", not "your limit" |
| Tests beyond the standard set | no sector, equity funds in the base |

### PF_CONTRIBUTION_001

**Which holdings drive the result** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Portfolio › Overview, Holding Analytics, Stock Analytics, US & Crypto |
| Metric inputs | gain or loss per symbol, today and overall |
| Formula and source | share of all gains, and separately of all losses |
| Required data | cost and price |
| Thresholds and their origin | DRIVEN_BY_FEW when three symbols make half of all gains or losses [def: a majority] |
| Conditions and result classes | DRIVEN_BY_FEW; SPREAD |
| Supporting evidence | shares and count |
| Contradictory evidence | totals near zero, where shares of the net would mislead |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Three holdings make up {share} of all gains. |
| Limit always stated | shares are of gains and losses apart, never of the net |
| Tests beyond the standard set | net near zero, mixed signs |

### PF_TODAY_001

**Today against the Nifty** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Overview, Daily Log |
| Metric inputs | value-weighted change today; Nifty change on the same session |
| Formula and source | difference in points |
| Required data | both on the same two sessions |
| Thresholds and their origin | 0.1 point is "the same" [choice] |
| Conditions and result classes | AHEAD; BEHIND; SAME; DATES_DIFFER |
| Supporting evidence | both changes, share of holdings up |
| Contradictory evidence | none |
| Missing data | DATES_DIFFER when sessions differ |
| Evidence grade | B |
| Sentence | Holdings changed {change} today against {nifty} for the Nifty. |
| Limit always stated | one day says little. The reason is not known |
| Tests beyond the standard set | holding with no day change, ETF priced elsewhere |

### PF_REALISED_UNREALISED_001

**Booked and open results** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Performance, Stock Analytics, Holdings |
| Metric inputs | realised profit in the range; unrealised at its end; charges |
| Formula and source | as stored, `portfolio/trade_reports.py:224` |
| Required data | PF_DATA_GAPS_001 |
| Thresholds and their origin | none |
| Conditions and result classes | two separate facts |
| Supporting evidence | both figures with their dates |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Booked in {range}: {realised}. Still open at {end}: {unrealised}. |
| Limit always stated | a period figure and a lifetime figure are never added. Realised is before charges. Neither is a yearly return |
| Tests beyond the standard set | range without sales, uncosted sale |

### PF_BENCHMARK_001

**Return against the index** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Benchmarks |
| Metric inputs | XIRR of the trades and of the same cash in four indices |
| Formula and source | difference in points; indices beaten of 4, `portfolio/trade_reports.py:382` |
| Required data | first index close on or before the first trade |
| Thresholds and their origin | 1 point is "about the same" [choice] |
| Conditions and result classes | AHEAD; BEHIND; SAME; NOT_COMPARABLE |
| Supporting evidence | both rates, start dates |
| Contradictory evidence | index history that starts after the first trade |
| Missing data | NOT_COMPARABLE |
| Evidence grade | B |
| Sentence | The trades returned {xirr} a year against {index_xirr} for the same cash in the {index}. |
| Limit always stated | leaves out charges and dividends. It is not skill, and the page's word "alpha" is not used |
| Tests beyond the standard set | index starting late, dividends present |

### PF_PAYOFF_001

**Wins, losses and break-even** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Performance, Strategy Lab, Trade Journal, Intraday |
| Metric inputs | win rate, average win, average loss, trades |
| Formula and source | break-even win rate = average loss ÷ (average win + average loss) |
| Required data | 20 closed trades [app, as the F&O backtest] |
| Thresholds and their origin | none |
| Conditions and result classes | ABOVE_BREAKEVEN; BELOW_BREAKEVEN; TOO_FEW |
| Supporting evidence | win rate, break-even rate, trades |
| Contradictory evidence | PF_DATA_GAPS_001 |
| Missing data | a sentinel (999 or 10) is shown as "no losing trades" |
| Evidence grade | B |
| Sentence | {win_rate} of {trades} trades made money. With these average sizes, {breakeven} was needed to break even. |
| Limit always stated | before charges. One sale in parts counts as several trades |
| Tests beyond the standard set | no losing trades, 19 and 20 trades |

### PF_DRAWDOWN_001

**Falls from a peak** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Performance, Allocation |
| Metric inputs | largest fall and its dates; volatility |
| Formula and source | as stored |
| Required data | 120 days and 70% of weight with prices for the Allocation figure [app] |
| Thresholds and their origin | the user's tolerance, default 25% [app] |
| Conditions and result classes | ABOVE_TOLERANCE; WITHIN_TOLERANCE; NOT_ENOUGH |
| Supporting evidence | fall, dates, tolerance |
| Contradictory evidence | none |
| Missing data | NOT_ENOUGH |
| Evidence grade | B |
| Sentence | The largest fall was {fall}, from {peak_date} to {low_date}. |
| Limit always stated | on Allocation it applies today's weights to past prices, so it is what this mix would have done, not what happened |
| Tests beyond the standard set | 119 days, page's two different drawdowns named apart |

### PF_CORRELATION_001

**Holdings that move together** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Review |
| Metric inputs | pairs with correlation above the limit |
| Formula and source | `portfolio/analysis.py` |
| Required data | 60 common days |
| Thresholds and their origin | 0.8 [app] |
| Conditions and result classes | PAIRS; NONE; NOT_ENOUGH |
| Supporting evidence | number of pairs, their joint weight |
| Contradictory evidence | none |
| Missing data | pairs without 60 days are counted |
| Evidence grade | B |
| Sentence | {pairs} pairs of holdings have moved closely together. They make up {weight} of equity. |
| Limit always stated | based on the past. Correlation often rises in a fall |
| Tests beyond the standard set | 59 and 60 days |

### PF_REVIEW_COUNTS_001

**What the review page lists** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Review |
| Metric inputs | holdings over a limit, hard to sell, or without a score |
| Formula and source | counts by reason |
| Required data | settings |
| Thresholds and their origin | volatility 45%; position 10% of median daily value traded [app] |
| Conditions and result classes | counts |
| Supporting evidence | each reason |
| Contradictory evidence | none |
| Missing data | holdings without a score are named as such |
| Evidence grade | A |
| Sentence | {over_limit} holdings are over a limit and {no_score} have no score. |
| Limit always stated | the page's action words (Reduce, Replace, Avoid and so on) are not repeated. Tax and costs are ignored there |
| Tests beyond the standard set | action word in a reason (must be removed) |

### PF_CHARGES_001

**Cost of trading** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › P&L Report |
| Metric inputs | charges, gross profit, turnover |
| Formula and source | charges ÷ gross profit; charges ÷ turnover |
| Required data | gross profit above zero for the first |
| Thresholds and their origin | none |
| Conditions and result classes | value; NOT_MEANINGFUL |
| Supporting evidence | largest part of the charges |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Estimated charges were {share} of gross profit. |
| Limit always stated | published rates, not contract notes. Daily nets on the page do not add up to its headline |
| Tests beyond the standard set | gross loss |

### PF_TAX_001

**Use of the yearly exemption** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Tax Center |
| Metric inputs | long- and short-term gains, exemption used |
| Formula and source | `portfolio/trade_engine.py:681` |
| Required data | PF_DATA_GAPS_001 |
| Thresholds and their origin | ₹1.25 lakh from FY 2024-25 [app] |
| Conditions and result classes | value |
| Supporting evidence | gains by kind, financial year |
| Contradictory evidence | intraday profit counted as short-term gain |
| Missing data | sales waiting for a cost are counted |
| Evidence grade | C |
| Sentence | {share} of the long-term exemption for {year} is used. |
| Limit always stated | the app's estimate. Surcharge, cess and brought-forward losses are not included, so tax payable is never stated |
| Tests beyond the standard set | year without sales, intraday lots |

### PF_BUCKET_001

**Results by holding period, sector, weekday** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | Portfolio › Behaviour, Alpha Analysis, Strategy Lab |
| Metric inputs | trades and profit per bucket |
| Formula and source | best bucket by total profit, only if it has enough trades |
| Required data | 20 trades in the bucket |
| Thresholds and their origin | 20 [app, same count as elsewhere] |
| Conditions and result classes | BUCKET_NAMED; TOO_FEW |
| Supporting evidence | trades, total, share of all profit |
| Contradictory evidence | a single trade that makes the bucket |
| Missing data | TOO_FEW |
| Evidence grade | C |
| Sentence | Trades held {bucket} made the most, {share} of all profit over {trades} trades. |
| Limit always stated | a weekday or month is never given as a cause. The app has three definitions of "best holding period"; this rule uses total profit and says so |
| Tests beyond the standard set | 19 and 20 trades, one large trade |

### PF_BREADTH_001

**How many holdings are in profit** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Holdings, Heatmap, Holding Analytics |
| Metric inputs | holdings above cost, below cost, unpriced |
| Formula and source | counts; share of cost in losing holdings |
| Required data | price |
| Thresholds and their origin | none |
| Conditions and result classes | counts |
| Supporting evidence | counts and shares |
| Contradictory evidence | none |
| Missing data | unpriced holdings counted apart (the page counts them as gainers) |
| Evidence grade | A |
| Sentence | {up} of {priced} priced holdings are above cost. |
| Limit always stated | number of holdings, not money |
| Tests beyond the standard set | unpriced holding, zero gain |

### PF_GLOBAL_001

**Foreign shares and crypto** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › US & Crypto |
| Metric inputs | value per line in rupees |
| Formula and source | split between shares and crypto; lines with typed-in values |
| Required data | value per line |
| Thresholds and their origin | none |
| Conditions and result classes | split; TYPED_VALUES |
| Supporting evidence | shares, number of typed values |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | B |
| Sentence | {crypto_share} of this page is crypto and the rest foreign shares. {typed} values were typed in. |
| Limit always stated | a dollar cost is converted at today's rate, so rupee gains leave out the currency move |
| Tests beyond the standard set | missing cost |

### PF_PROJECTION_001

**What drives the projection** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | Portfolio › Projections |
| Metric inputs | rate, years and monthly amount from the browser |
| Formula and source | share of the end value that is growth |
| Required data | the rate's source |
| Thresholds and their origin | none |
| Conditions and result classes | value; RATE_ASSUMED when there is no XIRR |
| Supporting evidence | inputs |
| Contradictory evidence | none |
| Missing data | RATE_ASSUMED: the page then uses 12% while still calling it "Your XIRR" |
| Evidence grade | C |
| Sentence | At {rate} a year, {growth_share} of the end figure is growth and the rest is money put in. |
| Limit always stated | arithmetic on an assumed rate. Not a forecast |
| Tests beyond the standard set | no XIRR |

### PF_POSITIONS_001

**Positions snapshot** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Portfolio › Positions |
| Metric inputs | open and closed count, snapshot time |
| Formula and source | counts |
| Required data | a snapshot |
| Thresholds and their origin | none |
| Conditions and result classes | counts; OLD_SNAPSHOT |
| Supporting evidence | snapshot time |
| Contradictory evidence | none |
| Missing data | "no positions stored" |
| Evidence grade | A |
| Sentence | {open} positions are open as of {time}. |
| Limit always stated | F&O and shares are not separated in this table |
| Tests beyond the standard set | snapshot from an earlier day |


## A7. Markets, derivatives and the remaining pages

Rules for the market pages come first, then the other F&O pages.

> **As built (markets):** the code is right where it differs from the tables below (`backend/app/insights/registry_markets.py`, `rules/markets.py`, `backend/app/markets/explain.py`). The main differences: what is usual is worked out again each time from the stored sessions before the day, for the same list (all shares on 23 December 2026: 34% and 60% rising, a gap between Nifty 50 and Nifty 500 of −0.17 and +0.13 points, 6 points for a change over five sessions); how long a quadrant lasts is a rule of its own, MS_SPELLS_001; foreign flows are added over the last 20 stored days; the condition of the market is not repeated on Opportunities.

### MK_BREADTH_001

**Rising and falling shares** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Daily |
| Metric inputs | advances and declines, chosen universe |
| Formula and source | share rising = advances ÷ (advances + declines) |
| Required data | a finished session |
| Thresholds and their origin | lower and upper quarter of our 806 stored sessions: 34% and 60% for all shares, 35% and 64% for the Nifty 500 [measured] |
| Conditions and result classes | FEW_ROSE; USUAL; MANY_ROSE |
| Supporting evidence | both counts and the share |
| Contradictory evidence | MK_SIZE_GAP_001: index up while most shares fell |
| Missing data | silent |
| Evidence grade | A |
| Sentence | {advances} shares rose and {declines} fell, {place_word} for this market. |
| Limit always stated | the page has two sources for this count that can differ. NSE's bhavcopy is used |
| Tests beyond the standard set | session still open, watchlist universe (no history) |

### MK_SIZE_GAP_001

**Large companies against the rest** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Daily, Structure |
| Metric inputs | Nifty 50 and Nifty 500 change |
| Formula and source | difference in points |
| Required data | both indices on the session |
| Thresholds and their origin | usual range from stored closes, to be measured in A7 [measured, pending] |
| Conditions and result classes | LARGE_AHEAD; REST_AHEAD; TOGETHER |
| Supporting evidence | both changes |
| Contradictory evidence | MK_BREADTH_001 |
| Missing data | silent |
| Evidence grade | A |
| Sentence | The Nifty 50 changed {n50} against {n500} for the Nifty 500. |
| Limit always stated | the Nifty 50 is itself most of the Nifty 500 by value, so the gap understates the difference |
| Tests beyond the standard set | opposite signs |

### MK_AVERAGES_001

**Shares above their averages** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Daily, Structure |
| Metric inputs | share above the 20-, 50- and 200-day averages; change over 5 sessions |
| Formula and source | change in points |
| Required data | `market_breadth_daily` |
| Thresholds and their origin | a 5-session change over 6 points is in the top quarter for all shares [measured]; levels 40, 50 and 60% as in the settings [app] |
| Conditions and result classes | BROADENING; NARROWING; LITTLE_CHANGED |
| Supporting evidence | all three shares now and a week ago |
| Contradictory evidence | index moving the other way |
| Missing data | silent |
| Evidence grade | A |
| Sentence | {above_200} of shares are above their 200-day average, {change} from a week ago. |
| Limit always stated | today's share list is applied to past days |
| Tests beyond the standard set | change of 5.9 and 6.1 points |

### MK_HIGHS_LOWS_001

**New highs and lows** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Daily |
| Metric inputs | 52-week highs and lows |
| Formula and source | difference and ratio |
| Required data | 200 traded sessions per share |
| Thresholds and their origin | none |
| Conditions and result classes | MORE_HIGHS; MORE_LOWS; EVEN |
| Supporting evidence | both counts |
| Contradictory evidence | a falling index with more highs |
| Missing data | silent |
| Evidence grade | A |
| Sentence | {highs} shares made a 52-week high and {lows} a low. |
| Limit always stated | stored prices start in September 2023, so "all-time" is never said |
| Tests beyond the standard set | equal counts |

### MK_SECTORS_001

**Sectors that led and lagged** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Daily |
| Metric inputs | official index change per sector |
| Formula and source | best and worst; count rising |
| Required data | NSE sector indices |
| Thresholds and their origin | none |
| Conditions and result classes | ranking |
| Supporting evidence | changes, count |
| Contradictory evidence | sector mapped to its closest index |
| Missing data | silent |
| Evidence grade | A |
| Sentence | {best_sector} led and {worst_sector} was weakest. {rising} of {sectors} sectors rose. |
| Limit always stated | rotation classes on this page come from Structure and use the Nifty 50, although the page text says Nifty 500. The benchmark is named correctly here |
| Tests beyond the standard set | closest-index sector |

### MK_PARTICIPATION_001

**Volume and delivery behind the moves** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Daily (Unusual volume, Expansion, Closing, Accumulation, Delivery) |
| Metric inputs | rows passing the chosen section's own limits |
| Formula and source | count, split by price up and down; share of the list |
| Required data | finished session for delivery |
| Thresholds and their origin | each section's limits, for example volume 2 times and delivery 5 points up [app] |
| Conditions and result classes | counts |
| Supporting evidence | limits in words |
| Contradictory evidence | accumulation score on a falling price |
| Missing data | open session: delivery is not available and volume is part of a day |
| Evidence grade | B |
| Sentence | {count} shares traded at least {limit} times their usual volume, {up} of them on a rising price. |
| Limit always stated | delivery does not show who bought. The accumulation score has not been tested against later returns |
| Tests beyond the standard set | open session, filter set by the user |

### MK_SHORTLIST_001

**What the research shortlist asks for** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | Markets › Daily (Research shortlist) |
| Metric inputs | seven checks per row, today in the browser only |
| Formula and source | count per number of checks met; the check that fails most |
| Required data | the seven checks moved to the server |
| Thresholds and their origin | 4 of 7 [app] |
| Conditions and result classes | counts |
| Supporting evidence | checks and their dates |
| Contradictory evidence | checks from different dates |
| Missing data | a check without data is "not read" |
| Evidence grade | B |
| Sentence | {count} shares meet {met} of the 7 checks. {check_name} is the one most of them miss. |
| Limit always stated | a filter, not a view on any share |
| Tests beyond the standard set | check without data |

### MS_CONDITION_001

**Condition of the market** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Structure; Opportunities |
| Metric inputs | condition, `reasons`, `condition_since` |
| Formula and source | `markets/structure/structure.py:110` |
| Required data | Nifty 500 and all-share breadth |
| Thresholds and their origin | 40, 50 and 60% [app] |
| Conditions and result classes | STRONG_BULLISH; BULLISH; WEAKENING; BEARISH; CONSOLIDATION |
| Supporting evidence | the three stored facts and the rule that decided |
| Contradictory evidence | MK_AVERAGES_001 moving the other way |
| Missing data | silent |
| Evidence grade | B |
| Sentence | The app calls the market "{condition}" since {since}, because {deciding_rule}. |
| Limit always stated | the deciding rule is not returned today and needs one new field. It always uses the Nifty 500, whatever benchmark is chosen |
| Tests beyond the standard set | each condition, benchmark changed on the page |

### MS_ROTATION_001

**Where sectors stand** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Structure |
| Metric inputs | quadrant per index, rank, weakening kind |
| Formula and source | counts per quadrant; top three by rank; newly weakening |
| Required data | chosen level, benchmark and timeframe |
| Thresholds and their origin | 100 on both axes [app] |
| Conditions and result classes | counts and names |
| Supporting evidence | ranks and dates of the last move |
| Contradictory evidence | LEADING index whose price is falling |
| Missing data | silent |
| Evidence grade | B |
| Sentence | {leading} indices lead and {lagging} lag. {names} moved to weakening this week. |
| Limit always stated | the stored sentence for a leading index in a downtrend reads "Close to the benchmark, with no clear relative trend", which contradicts its figures. The rule uses the figures |
| Tests beyond the standard set | that case, unfinished week |

### MS_BREADTH_INDEX_001

**Breadth inside one index** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Structure (Breadth, History, index detail) |
| Metric inputs | share of members above averages and ahead of the index; past transitions |
| Formula and source | counts; median days in a quadrant |
| Required data | 10 members |
| Thresholds and their origin | none |
| Conditions and result classes | BROAD at 60% or more; NARROW under 40%; MIXED [app levels] |
| Supporting evidence | members ahead, of all members |
| Contradictory evidence | index rank against share of members ahead |
| Missing data | indices under 10 members state counts only |
| Evidence grade | B |
| Sentence | {ahead} of {members} members are ahead of the {index}. |
| Limit always stated | today's members are used for the past. History is short and its cases overlap |
| Tests beyond the standard set | 9 and 10 members |

### MC_RATES_001

**Rates and inflation** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Markets › Macro |
| Metric inputs | repo rate, consumer inflation, 10-year yields in India and the US |
| Formula and source | repo − inflation; India 10-year − repo; India − US 10-year |
| Required data | each series with its date |
| Thresholds and their origin | none: values only |
| Conditions and result classes | three differences |
| Supporting evidence | both values and dates of each |
| Contradictory evidence | series dates more than a month apart |
| Missing data | a stale series removes its line |
| Evidence grade | B |
| Sentence | The repo rate is {gap} points {above_below} inflation ({repo_date}, {cpi_date}). |
| Limit always stated | no reading on what this means for shares. Policy direction is not predicted |
| Tests beyond the standard set | stale series, base change of the inflation index |

### MC_FLOWS_001

**Foreign flows and the rupee** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | Markets › Macro |
| Metric inputs | daily foreign net investment in equity and debt; USD/INR |
| Formula and source | sum and run of same-sign days over the stored days |
| Required data | 5 days |
| Thresholds and their origin | none |
| Conditions and result classes | NET_IN; NET_OUT; MIXED |
| Supporting evidence | sum, days, largest sectors by flow |
| Contradictory evidence | debt and equity in opposite directions |
| Missing data | silent |
| Evidence grade | A |
| Sentence | Foreign investors were net {in_out} in shares by {amount} over {days} sessions. |
| Limit always stated | a higher USD/INR means a weaker rupee. Flows are not said to cause price moves |
| Tests beyond the standard set | revised value, missing day |

### MC_FRESHNESS_001

**Readings that are old** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Macro |
| Metric inputs | `stale` per series |
| Formula and source | count |
| Required data | none |
| Thresholds and their origin | 10, 100, 200 and 800 days [app] |
| Conditions and result classes | count and names |
| Supporting evidence | dates |
| Contradictory evidence | none |
| Missing data | not applicable |
| Evidence grade | A |
| Sentence | {count} readings are past their usual update date: {names}. |
| Limit always stated | the nightly job is paused until 23 Jan 2027, so more will age until then |
| Tests beyond the standard set | none stale |

### RC_RESULTS_001

**Results reported on a day** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | Markets › Macro (results calendar); F&O › Calendar (results) |
| Metric inputs | companies reporting, surprise %, status |
| Formula and source | counts ahead and behind estimates among comparable ones |
| Required data | an estimate on the same basis |
| Thresholds and their origin | hidden when the range is 10 times wide or the two sources differ by more than 10% [app] |
| Conditions and result classes | counts; NOT_COMPARABLE count |
| Supporting evidence | number compared |
| Contradictory evidence | none |
| Missing data | counted apart |
| Evidence grade | B |
| Sentence | {reported} companies reported. Of {comparable} with a comparable estimate, {ahead} were ahead. |
| Limit always stated | whether you hold a company is private. It is counted on screen only and never sent |
| Tests beyond the standard set | doubtful estimate, day without results |

> **As built (F&O):** the code is right where it differs from the tables below (`backend/app/insights/registry_fno.py`, `rules/derivatives.py`, `rules/flows.py`, `backend/app/fno/web/explain_pages.py`, `backend/app/fno/analysis/verdicts.py`). The main differences: volatility is Low, Usual or High, never cheap or expensive; figures of the last close name their day when the price above them is newer; volume and futures figures of one name come from the Screener.

### DV_EXPECTED_MOVE_001

**Range implied by option prices** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Overview, Chain, Volatility, Strategy wizard, Expiry trades; chart › Options |
| Metric inputs | forward price, ATM IV, days to expiry |
| Formula and source | forward × IV × √years, `fno/analysis/chain.py:189` |
| Required data | a live or closing chain |
| Thresholds and their origin | none |
| Conditions and result classes | value |
| Supporting evidence | low, high, expiry |
| Contradictory evidence | results or an event before expiry |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Option prices imply a move of about {move} by {expiry}, from {low} to {high}. |
| Limit always stated | "about two times in three" is a property of the model. The Strategy page centres the range on the spot price and this one on the forward |
| Tests beyond the standard set | expiry day, wide quotes |

### DV_IV_STANDING_001

**Volatility against its own past** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Volatility, Overview, IV chart, Stock data |
| Metric inputs | 30-day IV and its past readings |
| Formula and source | `fno/analysis/history.py:106` |
| Required data | 60 closes |
| Thresholds and their origin | 25 and 75% [app, `side.tsx`] |
| Conditions and result classes | LOW; USUAL; HIGH; NOT_ENOUGH |
| Supporting evidence | percentile, rank, number of days |
| Contradictory evidence | rank stretched by one spike |
| Missing data | NOT_ENOUGH |
| Evidence grade | B |
| Sentence | 30-day implied volatility is higher than {percentile} of the last {days} closes. |
| Limit always stated | five figures in the app share the name "IV percentile". Only this one compares like with like. The page's words "Cheap" and "Expensive" become "low" and "high" |
| Tests beyond the standard set | 59 and 60 days, chosen span of 3 years |

### DV_IV_GAP_001

**Implied against recent actual movement** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Volatility, Overview |
| Metric inputs | 30-day IV; 20-day actual volatility |
| Formula and source | difference in points |
| Required data | 20 returns |
| Thresholds and their origin | 0.5 point [app] |
| Conditions and result classes | IV_ABOVE; IV_BELOW; ABOUT_THE_SAME |
| Supporting evidence | both figures |
| Contradictory evidence | event before expiry |
| Missing data | silent |
| Evidence grade | B |
| Sentence | Options price in {iv} a year against {actual} seen lately. |
| Limit always stated | does not say that selling options is safe or that volatility will fall back |
| Tests beyond the standard set | live IV beside a closing figure |

### DV_TERM_SKEW_001

**Near against far, PE against CE** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Volatility |
| Metric inputs | ATM IV per expiry; IV at equal delta on both sides |
| Formula and source | near − far; PE IV − CE IV at 0.25 delta |
| Required data | two expiries; quotes on both sides |
| Thresholds and their origin | 0.5 point for the slope [app band]; skew range to be measured [pending] |
| Conditions and result classes | NEAR_HIGHER; FAR_HIGHER; FLAT; skew value |
| Supporting evidence | both IVs and expiries |
| Contradictory evidence | event inside the near expiry |
| Missing data | silent |
| Evidence grade | B |
| Sentence | The near expiry is priced at {near_iv} and the far one at {far_iv}. |
| Limit always stated | the last two days before expiry are noisy and are left out |
| Tests beyond the standard set | event in one expiry, missing quotes |

### DV_STRADDLE_RECORD_001

**Past expiries against the straddle's cost** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Volatility |
| Metric inputs | expiries where the move beat the cost |
| Formula and source | `fno/analysis/history.py:127` |
| Required data | 20 expiries |
| Thresholds and their origin | 20 [app] |
| Conditions and result classes | count; TOO_FEW |
| Supporting evidence | count of all, average difference |
| Contradictory evidence | none |
| Missing data | TOO_FEW |
| Evidence grade | C |
| Sentence | The price moved more than the straddle cost in {wins} of {expiries} expiries. |
| Limit always stated | before charges. The past does not set the next one |
| Tests beyond the standard set | 19 and 20 expiries |

### DV_STRADDLE_PRICE_001

**How the watched straddle moved** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Straddles, Live charts |
| Metric inputs | combined price now, at the previous close, VWAP, high and low of the span |
| Formula and source | change %; place within the span |
| Required data | points in the span |
| Thresholds and their origin | none |
| Conditions and result classes | values |
| Supporting evidence | strike and expiry of the set |
| Contradictory evidence | a moving straddle that changed strike |
| Missing data | silent |
| Evidence grade | A |
| Sentence | The {strike} straddle is at {price}, {change} from the previous close. |
| Limit always stated | not a profit or loss: no entry price and no charges |
| Tests beyond the standard set | strike changed in the span, daily points (no VWAP) |

### DV_LIVE_CHARTS_001

**The charts shown** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Live charts |
| Metric inputs | first and last value of each visible chart |
| Formula and source | change over the span |
| Required data | list of visible charts |
| Thresholds and their origin | dead bands of the matching rules [app] |
| Conditions and result classes | changes, one line per chart |
| Supporting evidence | values and times |
| Contradictory evidence | SH_CONFLICT_001 pairs |
| Missing data | hidden charts are not read |
| Evidence grade | A |
| Sentence | {chart_name} went from {first} to {last}. |
| Limit always stated | eleven charts are never added up into one signal. "Change" here is against the point before, not the previous close |
| Tests beyond the standard set | two charts visible, different expiries per chart |

### DV_CHAIN_QUALITY_001

**Can the quotes be trusted** · version 1 · group 2 from stored data · page rule

| Field | |
|---|---|
| Page | F&O › Chain, Overview, Strategy |
| Metric inputs | last-trade age, spread near the money, quote source |
| Formula and source | share of old quotes; widest spread within 5 strikes |
| Required data | a live chain |
| Thresholds and their origin | spread 0.40 [app, `MAX_SPREAD`] |
| Conditions and result classes | GOOD; THIN; CLOSING_PRICES |
| Supporting evidence | shares, source, time |
| Contradictory evidence | none |
| Missing data | CLOSING_PRICES outside market hours |
| Evidence grade | A |
| Sentence | Quotes are from {source} at {time}. {old_share} of strikes have an old last trade. |
| Limit always stated | says nothing about fair value |
| Tests beyond the standard set | market closed, one-sided quotes |

### DV_LIST_COUNTS_001

**F&O names by reading** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › Screener, Watchlist, Technical signals |
| Metric inputs | filtered rows; future change, `oi_action`, volume ratio, IV percentile, signals |
| Formula and source | SH_LIST_MIX_001 on each |
| Required data | filters from the browser |
| Thresholds and their origin | volume 1.5 times; IV percentile 20 and 80 [app] |
| Conditions and result classes | counts |
| Supporting evidence | filters in words |
| Contradictory evidence | live prices beside closing put-call ratios |
| Missing data | names without a value are counted apart |
| Evidence grade | A |
| Sentence | {up} of {shown} names are up. {spikes} trade at 1.5 times their usual volume or more. |
| Limit always stated | a top name "is not a suggestion", as the page says. Watchlist names are not sent |
| Tests beyond the standard set | live mode, unfinished week |

### DV_SIGNAL_RECORD_001

**Record of one technical signal** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Technical signals, Stock data |
| Metric inputs | times seen, share that rose, usual share |
| Formula and source | `fno/analysis/signals.py` |
| Required data | 10 cases |
| Thresholds and their origin | 10 [app] |
| Conditions and result classes | ABOVE_USUAL; BELOW_USUAL; TOO_FEW |
| Supporting evidence | all three figures |
| Contradictory evidence | overlapping cases |
| Missing data | TOO_FEW |
| Evidence grade | C |
| Sentence | After this signal the price rose in {rose} of {times} cases, against {usual} usually. |
| Limit always stated | a touch of an average is not a crossover or support |
| Tests beyond the standard set | 9 and 10 cases |

### DV_STRATEGY_001

**A strategy's payoff** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Strategy, Strategy wizard, Expiry trades, Learn, Drafts |
| Metric inputs | legs and settings from the browser; `/payoff` result |
| Formula and source | `fno/analysis/payoff.py` |
| Required data | a price for each leg |
| Thresholds and their origin | none |
| Conditions and result classes | LIMITED_LOSS or UNLIMITED_LOSS; break-evens; stored warnings |
| Supporting evidence | maximum profit and loss, break-evens as % of price, chance at expiry |
| Contradictory evidence | events before expiry |
| Missing data | a leg without a price: no figures |
| Evidence grade | B |
| Sentence | This position makes money between {low} and {high} at expiry. The largest loss is {loss_word}. |
| Limit always stated | the chance is a model figure at expiry. Whether the trade suits you is not said. Wizard results are not ranked by likelihood |
| Tests beyond the standard set | two expiries, unlimited loss, wizard before "Go" |

### DV_BIGMOVE_001

**Checks for a big move** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Big moves |
| Metric inputs | six checks, direction, tested average |
| Formula and source | `fno/analysis/bigmove.py:32` |
| Required data | 5-minute candles |
| Thresholds and their origin | as in the module [app] |
| Conditions and result classes | checks met of 6 |
| Supporting evidence | names of the missing checks; tested average and range |
| Contradictory evidence | the test result |
| Missing data | silent |
| Evidence grade | C |
| Sentence | {met} of 6 checks are met. In the app's own test these signals lost money on average. |
| Limit always stated | that sentence is typed into the page and must be read from the stored test before it is used |
| Tests beyond the standard set | stored test missing |

### DV_BACKTEST_001

**What a backtest showed** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Backtest |
| Metric inputs | trades, average, range, worst year, estimated exits |
| Formula and source | the verdict now in `Backtest.tsx`, moved to the server |
| Required data | 20 trades |
| Thresholds and their origin | 20; range above or below zero [app] |
| Conditions and result classes | MADE_MONEY; LOST_MONEY; COULD_BE_LUCK; TOO_FEW |
| Supporting evidence | average and its range |
| Contradictory evidence | share of the total from the best trade |
| Missing data | silent |
| Evidence grade | C |
| Sentence | Over {trades} trades the average was {average}. The range of {range} {includes_word} zero. |
| Limit always stated | stops are checked once a day and spreads are assumed. The best of many strategies looks better than it is |
| Tests beyond the standard set | 19 and 20 trades, range touching zero |

### FL_VIEW_001

**Participants' positions** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › FII / DII (Summary, Futures and options, FII history) |
| Metric inputs | net contracts and the day's change per participant and segment |
| Formula and source | `lean` and `grade` in `fno/analysis/flows.py` |
| Required data | two days |
| Thresholds and their origin | index futures 20 and 50%; stock futures 6 and 25%; index options 5 and 20% of all contracts [app] |
| Conditions and result classes | BULLISH, BEARISH or INDECISIVE, with MILD, MEDIUM or STRONG |
| Supporting evidence | net, change, share of all contracts |
| Contradictory evidence | FL_OPPOSITE_001 |
| Missing data | no earlier day: silent |
| Evidence grade | B |
| Sentence | {who} hold net {side_word} contracts in {segment} and {added_cut} them today. |
| Limit always stated | positions may be hedges. Two tabs tag by the day's change alone, so one day can read three ways. This rule uses the Summary tab's and says so |
| Tests beyond the standard set | net and change with opposite signs, day after an expiry |

### FL_OPPOSITE_001

**Participants on opposite sides** · version 1 · group 3 new logic · page rule

| Field | |
|---|---|
| Page | F&O › FII / DII |
| Metric inputs | FL_VIEW_001 for FII, Pro, Client and DII |
| Formula and source | pairs with opposite views at MEDIUM or more |
| Required data | two participants |
| Thresholds and their origin | as FL_VIEW_001 [app] |
| Conditions and result classes | OPPOSITE; SAME; MIXED |
| Supporting evidence | both views |
| Contradictory evidence | none |
| Missing data | silent |
| Evidence grade | B |
| Sentence | {who_a} and {who_b} stand on opposite sides in {segment}. |
| Limit always stated | every contract has two sides, so opposite positions are normal |
| Tests beyond the standard set | MILD views (silent) |

### FL_CASH_001

**Cash-market flows** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › FII / DII (Cash market) |
| Metric inputs | FII and DII net per day |
| Formula and source | sum, run of same-sign days |
| Required data | 5 days |
| Thresholds and their origin | ₹1,000 and 5,000 crore [app] |
| Conditions and result classes | NET_BUYERS; NET_SELLERS; MIXED for each |
| Supporting evidence | sums and runs |
| Contradictory evidence | the two on opposite sides |
| Missing data | silent |
| Evidence grade | A |
| Sentence | FIIs were net {word} of {amount} over {days} days, and DIIs net {dii_word} of {dii_amount}. |
| Limit always stated | FII figures are provisional. Daily and monthly tables must not be mixed |
| Tests beyond the standard set | month still running |

### CA_EVENTS_001

**Events ahead** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Calendar (economic, results, holidays); Overview |
| Metric inputs | events, dates, impact, estimated or confirmed |
| Formula and source | next event; count in 7 days; events before the chosen expiry |
| Required data | the calendar file |
| Thresholds and their origin | none |
| Conditions and result classes | list |
| Supporting evidence | date, kind, estimated or confirmed |
| Contradictory evidence | none |
| Missing data | "nothing listed" |
| Evidence grade | A |
| Sentence | {count} high-impact releases fall before the {expiry} expiry. The next is {event} on {date}. |
| Limit always stated | the effect on prices is not said. Dates marked usual are estimates |
| Tests beyond the standard set | estimated date, holiday on an expiry |

### MD_BRIEF_001

**The day in fixed sentences** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Market analysis |
| Metric inputs | lines of `fno/analysis/daybrief.py` |
| Formula and source | as built today |
| Required data | a stored close |
| Thresholds and their origin | as in the module [app] |
| Conditions and result classes | the stored lines |
| Supporting evidence | each line |
| Contradictory evidence | sections that disagree |
| Missing data | silent |
| Evidence grade | A |
| Sentence | {stored_line} |
| Limit always stated | the page is headed with the next session's date but describes the last close. Your verdicts on the page are private |
| Tests beyond the standard set | expiry day, picked past day |

### DK_POSITIONS_001

**Open option positions** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Positions, Drafts |
| Metric inputs | net delta, decay per day, break-evens, days to expiry |
| Formula and source | `/payoff` on the ticked legs |
| Required data | a price for each leg |
| Thresholds and their origin | none |
| Conditions and result classes | UNLIMITED_LOSS flag; PHYSICAL_SETTLEMENT flag for stock legs near expiry; values |
| Supporting evidence | each figure |
| Contradictory evidence | none |
| Missing data | totals are blank when a price is missing |
| Evidence grade | A |
| Sentence | fixed text only: nearest break-even is {distance} away, first expiry in {days} days. |
| Limit always stated | real holdings, never sent to the AI. What to do is not said |
| Tests beyond the standard set | missing price, two expiries |

### DK_ORDERS_001

**Orders today** · version 1 · group 1 already calculated · page rule

| Field | |
|---|---|
| Page | F&O › Orders |
| Metric inputs | orders by state, rejected reasons, disabled exits |
| Formula and source | counts |
| Required data | Kite connected |
| Thresholds and their origin | none |
| Conditions and result classes | counts |
| Supporting evidence | broker's own message for a rejection |
| Contradictory evidence | none |
| Missing data | "Kite is not connected" |
| Evidence grade | A |
| Sentence | fixed text only: {done} done, {open} open, {rejected} rejected. |
| Limit always stated | never sent to the AI |
| Tests beyond the standard set | not connected, partly filled order |
