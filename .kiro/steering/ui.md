---
inclusion: always
---

# Interface rules

`ui-reference.html` at the repo root is the approved design for the cards,
tokens and charts. Reuse its markup, its CSS variables and its chart-drawing
code. Do not invent new styling. The page layout around the cards is the
sidebar shell described under Layout below.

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

## Layout: the sidebar shell

The page is a two-column grid: a 232px left sidebar and the content column.
There is no top navigation and no Patient/Clinic switch; Clinic is one of the
sections.

**Sidebar**, top to bottom:

1. The logo.
2. Six sections, each a button with an icon and a word. The active one is a
   black pill (`aria-current="page"`).

   | Section | Hash | Holds |
   |---|---|---|
   | Overview | `#overview` | state box, folded-period hero card, Referee summary, four tiles, diary source picker (samples and CSV upload) |
   | Log entry | `#log` | add-an-entry form, the 8 most recent entries with Edit, Export CSV, Analyse |
   | Ask Spectre | `#chat` | the conversation and the evidence panel |
   | Signal | `#signal` | period search, diary as recorded, full Referee, "How Spectre reads a diary" |
   | Calendar | `#calendar` | "Where you are now" gauge, "Next 30 days" grid |
   | Clinic | `#clinic` | the synthetic cohort table and its counters |

   Every section is reachable by its hash, so each is linkable. An unknown hash
   is ignored; an empty hash means Overview.
3. A contextual block pinned to the bottom:
   - On every section except Ask Spectre, the diary list. "My diaries" lists the
     user's own diaries, each with its name, entry count and status, then
     "+ New diary". A separate "Examples" group lists the four bundled synthetic
     samples, followed by a line saying they are synthetic.
   - On Ask Spectre, the thread list, each with its title, diary and message
     count, then "+ New thread".

   The selected diary or thread is marked in blue. It is never orange: being
   selected is not a certified signal.

**Top bar** over the content: the section title as the page's only `h1`, the
diary chip, the span chip, then the Ask bar on its own full-width row with four
suggestion chips. The Ask bar is the primary action, not a footer. It sends its
question to Ask Spectre. It is hidden on Ask Spectre, which has its own
composer, and on Clinic, which has an Ask bar about the selected patient.

**Ask Spectre.** Two columns of equal height: the conversation on the left, the
evidence panel (Folded, Referee, Diary tabs) on the right, following the last
answer. User messages are right-aligned in black. Each answer runs full width
on the blue-50 surface: a headline sentence, its key figures side by side, the
explanation, then a source line naming the result and the referee check. Key
figures are read from the Result, never from the answer text, and a
provisional candidate is never one of them. The composer offers only the
suggestion chips the offline answerer handles deterministically, and shows the
offline notice whenever no model answered.

**Under 760px** the sidebar becomes a horizontal scrolling strip holding the
logo and the six sections, and the contextual lists do not fit in it. The
user's diaries then appear in a "My diaries" card at the top of Overview, and
the examples remain reachable through the source picker on Overview. Cards
stack to one column, the calendar grid drops to 10 columns, Ask Spectre stacks
the evidence panel under the conversation, and the main padding respects
`env(safe-area-inset-bottom)`.

## Storage

The user's diaries and threads are kept in `localStorage`. Every access sits
inside `try/catch`, and the page says so when the browser is not keeping data.
Threads store the serialised Result their answers used, never the diary
entries. Only the serialised Result is ever sent to `/ask`.
