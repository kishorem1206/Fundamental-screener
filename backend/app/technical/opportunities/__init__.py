"""Daily Technical Opportunity Dashboard: five independent shortlists built from the stored scans.

Nothing here recomputes an indicator. It reads what the Bollinger scan (bb_scan, bb_confluence), the multi-timeframe
RSI/MACD scan (mtf_scan, mtf_confluence) and the entry refinement engine (technical/bollinger/refine.py) already measured on
completed candles, and applies each category's own qualification rules and ranking:

  upper           fresh upper Bollinger Band touch or breakout (categories.upper_touch)
  monthly_lower   price at, through or near the monthly lower band (categories.monthly_lower)
  div_macd        regular bullish RSI divergence AND a MACD bullish cross below zero, same timeframe (categories.div_macd)
  confluence      the highest multi-timeframe Bollinger confluence scores (categories.confluence)
  refined         setup quality kept apart from entry timing (categories.refined)

A stock may appear in several lists. A list holds only stocks that meet its rules: fewer than 20 qualifying means fewer
than 20 shown. These are research shortlists, not buy or sell calls.
"""
