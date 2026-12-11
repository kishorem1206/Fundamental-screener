"""Elliott Wave + Fibonacci engine (plan E1–E6, approved 11 Dec 2026; design in docs/specs/elliott_wave_design.md).

A count is one reading of the swings, never a fact. Each series yields a primary count, up to two alternates that
really differ, and the near misses with the rule each broke. Fibonacci sits inside the count: every count carries the
relationships of its next wave, the zone where independent relationships meet, and the price beyond which it fails.

  settings.py  every ratio, tolerance and threshold, with its source
  swings.py    ATR-relative zigzag on completed candles; confirmed pivots never move, the open leg is provisional
  momentum.py  Elliott Wave Oscillator (SMA5 − SMA35 of the median price), EWO and volume per wave
  rules.py     the hard rules, each returning the numbers it checked
  counts.py    candidate counts that end at the latest swing, guideline fit, primary / alternates / rejected
  fib.py       Fibonacci relationships per setup, confluence zones, projections, invalidation levels
  status.py    where price stands against the zone, in % and ATR
  engine.py    analyse(candles, tf) and analyse_arrays(...) for the chart patterns
  inspect.py   read-only command line: python -m app.technical.elliott.inspect SYMBOL --tf 1W

Research display only: zones and projections are reference levels, not targets or stops. This package feeds no score,
gate, Combined rank or decision.
"""
