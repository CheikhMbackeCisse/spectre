# Demonstration diaries

All four files are **synthetic demonstration data**. They are not records of any
person. Regenerate them with `python -m data.synthetic.build_samples`.

Filming order: `false_weekly`, `injected_26d`, `building_early`, `no_cycle`.

| file | what is in it | expected result |
|---|---|---|
| `false_weekly.csv` | Sunday logging habit only, no symptom cycle | `rejected` (weekday check) |
| `injected_26d.csv` | a known 26-day cycle over 240 days | `certified`, about 26 days |
| `building_early.csv` | the first 40 days of `injected_26d`: a real cycle, too little data | `building` (no period shown) |
| `no_cycle.csv` | noise, nothing injected | `not_significant` |
