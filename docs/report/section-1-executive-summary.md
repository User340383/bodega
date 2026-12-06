# 1. Executive summary

*Draft for the final report, Section 1 (half a page).*

**What it does.** Bodega helps the owner of a small, cash-based shop turn a handwritten sales page or a pasted message into clean sales records, and then into restocking guidance.
- **Capture:** the owner photographs the page or pastes the text. Claude reads it into a draft table, and the owner checks the highlighted values and confirms.
- **Analysis:** from confirmed sales, Bodega calculates each item's average sold per logged day, its trend (UP, DOWN or STABLE) and a suggested stock for the next 7 selling days.
- **Advice:** Claude writes plain-language advice, which is checked against those numbers before it is shown.
- **Without AI:** the owner can always type sales by hand, and every feature except AI reading and wording works without the AI.

**For whom.** Owners of informal neighborhood shops ("bodegas") who keep sales on paper or in chat messages, use a phone, and need low-effort guidance rather than an accounting system.

**Current state (2026-12-05).**
- **Live and delivered:**
  - live on Render at <https://bodega-web-7r8o.onrender.com>, deployed automatically from `main`;
  - every one of the 37 functional requirements is implemented and tested;
  - 849 backend and 165 frontend tests, with 96.1% and 92.2% branch coverage;
  - Claude evaluated on the benchmark set (2026-12-05): every value it prefilled without a warning was correct (293 of 293), it rejected 10 of 10 unreadable photos, and its advice wording was displayable for 80% of histories, all meeting the targets.
- **Safety in the pipeline:** every deployment runs the exact Docker images CI tested, is smoke-tested live, and rolls back automatically if it fails.
- **Acceptance testing:** five people outside the team completed the main scenarios on the live app, with no functional errors and an average satisfaction of 4.4/5.
- **Open items:** the core functionality is complete. Six non-functional requirements are partly delivered because a measurement is missing or an external provider's terms limit them:
  - a timed usability session (NFR-733);
  - NFR-703 measured on Render: it passes on a fast local machine but fails on a 4-CPU laptop;
  - availability during scheduled demo windows (NFR-721);
  - physical-phone and older-browser checks (NFR-761);
  - Render's log-retention plan (NFR-723);
  - the AI provider's 2-year exception for flagged inputs (NFR-716).
- Details are in Section 2.
