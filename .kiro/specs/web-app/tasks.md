# Web app — tasks

- [x] 1. Split `ui-reference.html` into `web/index.html`, `web/styles.css` and
      `web/app.js` with no visual change. Verify side by side before continuing.
- [ ] 2. Replace the synthetic `entries` generator with a `render(result)` that
      takes the API shape. Keep the generator behind a `?demo=1` flag so the
      page still renders with no backend.
- [ ] 3. Wire `POST /analyse` and the three bundled samples.
- [ ] 4. Build the four render states. Screenshot each.
- [ ] 5. Clinic view: `GET /cohort`, table rows, computed counters, row
      selection loading the patient view.
- [ ] 6. `POST /ask` and the answer panel, with the result's FAP and entry count
      shown beside every answer.
- [ ] 7. Responsive pass at 375px, 760px and 1440px. Fix overflow, check the
      bottom tab bar's safe-area padding.
- [ ] 8. Accessibility pass: chart text alternatives, focus order, verdicts
      carrying words not only colour.
