"""Read-only option analytics: pricing, chain metrics and payoff maths.

Nothing in this package can place, modify or cancel an order. It is separate from
the bot's `instruments`/`calendar` universe lock (NIFTY/SENSEX only) on purpose:
this layer also analyses BANKNIFTY and stock options, and must not loosen that lock.
"""
