fixture-multi.json is driven by run_multi.py (the stock harness clicks only the
choice root, which cannot tick a +/- counter):

  cd ICCPlus/tools/icc-harness
  uv run python <engine>/run_multi.py <engine>/fixture-multi.json choice-mul 5 2
