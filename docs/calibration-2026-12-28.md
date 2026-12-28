# Calibration record 2026-12-28

Run: `python3 scripts/calibrate.py` over `examples/golden-intake.json`,
18 cases, after relabelling case 17 (`chart ocr tools licence`) as
stuffed, as the 2026-12-23 second-labeller adjudication required.

- Stuffed detection: 17/18. The miss is case 17: the detector has no
  intent for finding tools. It is left as a known miss, because fixing
  the detector against this set would tune on the reporting set.
- Default floor 0.6 is still the best threshold on this set: false
  pass 0, false fail 1.
- The 2026-12-23 record's 18/18 used the label now known to be wrong.

Limits: small set, authored labels, one second labeller from the same
model family, and no separate reporting set. prov-001 stays provisional.
