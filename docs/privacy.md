# Bodega privacy and data handling

Milestone 3, section 9.8 asks the team to record what Bodega sends to its AI provider and how
long it keeps data. This page describes what the code does today. Each claim names the code and
the automated test that enforces it.

## 1. What leaves Bodega

| Call | Data sent | Never sent | Enforced by |
|---|---|---|---|
| Extraction, photo | Sanitized JPEG (re-encoded from pixels, no EXIF/XMP/IPTC/ICC, long edge ≤ 2,048 px) and fixed instructions | Original upload, GPS, device, capture time, file name, owner identity, past sales | `app/privacy.py` `sanitize_image`; `tests/test_privacy.py`, `tests/test_ingestion.py` |
| Extraction, text | Text after phone numbers and emails are replaced with `[removed]` (M3 9.5 pattern) | The unmasked text | `app/privacy.py` `mask_text`; `tests/test_masking.py` (50-case NFR-717 set) |
| Guidance wording | Item names and calculated figures only: suggested quantity, averages, trend, change %, window size | Prices, dates, raw rows, images, text, owner identity | `app/llm.py` `ItemEvidence`; `tests/test_grounding.py`, `tests/test_llm_provider.py` (NFR-713) |

Names written inside a photo are visible to the provider, because a photo can only be masked
after the model has read it. The capture screen says so (FR-214, exact M3 9.7 text). Contact
details that the model transcribes are masked before they are stored or shown.

All provider traffic is HTTPS from the backend. `AI_API_KEY` and the storage secrets are backend
environment variables only; they are never sent to the browser and never committed. CI runs a
gitleaks scan of the full history (NFR-712).

## 2. Retention in Bodega (FR-215, NFR-715, M3 7.4)

| Data | Kept until | Mechanism |
|---|---|---|
| Draft (`draft_payload`, masked values and confidence bands) | Confirmation | Set to null in the confirming transaction |
| Sanitized image and masked text | 30 days after upload | `RetentionService` (`app/retention.py`): references cleared, image deleted from the bucket after commit, retried while storage is down |
| Open submissions (NEEDS_VERIFICATION, AI_UNAVAILABLE, REJECTED) | 30 days, or when the owner discards them | Row and image deleted |
| Confirmed sales | Until the owner deletes the submission | `DELETE /api/v1/submissions/{id}`, typed-DELETE confirmation in History |
| Baseline snapshots | 30 days after their analysis date, or any deletion | Deleted by the sweep or with the submission |
| Application logs | Render workspace-plan log retention: 7 days (Hobby), 14 (Pro) or 30 (Scale/Enterprise); the team's plan is not confirmed (NFR-723) | JSON lines on stdout. Allow-listed fields only: no inputs, prompts, model output or access code (NFR-723) |

The sweep runs at startup and every 6 hours. Tests: `tests/test_final_contract.py` (purge,
storage outage, stale sweep, deletion).

**Difference from the SRS:** FR-215 and NFR-715 say 24 hours after confirmation or discard.
Milestone 3 section 3 clarified this to 30 days after upload. The code follows Milestone 3, and
the SRS text should be updated to match.

## 3. Provider terms (NFR-716)

NFR-716 allows only a provider whose terms say that submitted data is not used for training and
is kept no more than 30 days. Bodega's provider is the Anthropic API (Claude). It is called only
from the backend with `AI_API_KEY`, so the API's commercial terms apply, not the consumer Claude
app's.

**Published terms, checked on 2026-12-03 by José Javier Otazu:**

| Question | What Anthropic publishes | Source |
|---|---|---|
| Training | "By default, we will not use your inputs or outputs from our commercial products" to train models; the Anthropic API is named as a commercial product. Exceptions: feedback the customer explicitly sends (Bodega sends none) and data the customer chooses to allow. | [Is my data used for model training?](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training) (updated 2026-08-18) |
| Retention | "We automatically delete inputs and outputs on our backend within 30 days of receipt or generation." | [How long do you store my organization's data?](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data) (updated 2026-07-01) |
| Exceptions to 30 days | Longer only when the customer uses a longer-retention service (for example the Files API, which Bodega does not use), has agreed otherwise (for example zero data retention), when needed to enforce the Usage Policy (inputs flagged by trust and safety systems are kept up to 2 years), or when required by law. | same page |

**Assessment.** For Bodega's traffic, the published terms meet NFR-716: no training, deletion
within 30 days. The one gap is the Usage Policy exception: an input flagged by Anthropic's safety
systems can be kept up to 2 years. Bodega sends sanitized sales-log photos, masked text and
calculated figures, which are unlikely to be flagged, but the team cannot rule it out. A zero data
retention agreement would remove the gap; it needs a sales agreement with Anthropic and is listed
as future work.

**Account checklist (the owner of the account that issues `AI_API_KEY`).** The published terms
are defaults; an account can differ. Before the key is added to Render (deployment guide §13):

- [x] The account is an Anthropic API (Console) organization on the Commercial Terms, not a consumer plan.
- [x] The organization has not opted in to training (for example the Development Partner Program).
- [x] No custom retention is configured, and no Files API or other longer-retention feature is used with this key.
- [x] Name of the person who checked, and the date: Luis Heyaime, 2026-12-05.

What was seen in the Console (organization settings): the key is issued by a Console organization
(API keys page); **Data controls** shows "Allow user feedback" off and no training or Development
Partner Program option; the organization's data retention is the default, "enabled, 30 days", with no
custom arrangement. Bodega's backend makes no Files API calls.

**Status:** published terms recorded and assessed, and the account checklist completed by the key's
account owner on 2026-12-05. `AI_API_KEY` may now be set in production (D-38). The Usage Policy
exception above is the one remaining gap; it is why NFR-716 stays Partly delivered.

## 4. Known limits

- Removing metadata does not remove personal information visible in the photo itself, such as a
  customer's name written on the page. The model sees it; contact details it transcribes are
  masked before they are stored or shown.
- The phone pattern is M3 9.5's precise one, by team decision (M3 section 10), with two reviewed
  refinements: punctuation after a number no longer blocks masking (D-20), and `809 555 1234`,
  `(809) 555 1234` and a leading `1-` are also masked (D-28). The generic SRS "7+ digits" rule was
  rejected because it erased ordinary sales lines.
- What is **not** masked, on purpose: a bare digit run shorter than 10 digits (a unit price may
  have 7 digits, M3 5.4) and a 7-digit local number written with one space (`555 1234`), which
  cannot be told apart from a quantity and a price. A 7-digit number with a hyphen (`555-1234`)
  is masked.
- Confidence scores are the model's own estimates. They decide what the owner must check; they
  never let a value skip confirmation.
- Evaluation of masking and extraction, including the 20-message benchmark set, is in
  [ai-feature.md](ai-feature.md).
