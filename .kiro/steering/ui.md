---
inclusion: always
---

# Interface rules

`ui-reference.html` at the repo root is the approved design. Reuse its markup,
its CSS variables and its chart-drawing code. Do not invent new styling.

## Tokens

    page #F3F4F6   card #FFFFFF   edge #E8EAEE   hairline #F1F2F5
    ink  #0B0B0C   sub  #667085   mute  #98A1B0
    blue 50 #EFF6FF · 100 #DBEAFE · 200 #BFDBFE · 400 #60A5FA · 600 #2563EB · 700 #1D4ED8 · 900 #00497A
    signal #F58B00 · signal-50 #FFF4E3 · signal-700 #B86800
    status-ok #0F9D58 on #E8F5EE
    radius 16px cards, 999px pills · card padding 15px 17px · grid gap 12px

## Colour discipline

- **Orange means one thing: a signal the referee certified.** The folded
  attack window, the periodogram peak marker, the recovered period, the gauge
  arc. Nowhere else.
- Blue carries everything uncertified: raw entries, periodogram trace, the
  sequential ramp on the calendar.
- Green exists only as a status pill with a tick and a written word beside it.
  Green is never a data series: blue-orange passes colour-blind separation,
  green-orange does not.
- Any orange mark on white carries a visible text label — its contrast ratio is
  below 3:1 on its own.

## Charts

Four, all already written in the reference: phase fold (scatter), cycle gauge
(arc), periodogram (gradient area), diary timeline (hatched bars), plus the
30-day sequential calendar grid. Each has a hover tooltip. Axis text 13px,
direct labels 14px. One y-axis per chart, always.

## Layout

Top nav with a black pill on the active tab; Patient/Clinic segmented switch at
the right. Under 760px the top nav is replaced by a five-item bottom tab bar with
`env(safe-area-inset-bottom)` padding, cards stack to one column, the calendar
grid drops to 10 columns.

The Ask bar sits directly under the page title in both views, full width, with
four suggestion chips. It is the primary action, not a footer.
