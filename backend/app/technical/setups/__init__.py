"""Named swing-trading setups (the "Setups" tab of the Technical Screener): one module per method, on shared parts.

  common.py        daily bars with the averages every method reads, and the base (the rest after a rise)
  settings.py      every number the methods use, with its source
  qullamaggie.py   the Qullamaggie breakout, one stock at one close
  history.py       how past breakouts went, failures included

Research display only: a setup is a reason to look at a stock, not a call to buy or sell. Nothing here feeds a score,
a gate or the decision engine.
"""
