# Bodega AI feature

Owner: José Javier Otazu (extraction, privacy, evaluation). Guidance wording and grounding: Diushen Cabrera (section 3.4 and the guidance rows of section 6).

Bodega uses AI in two places. **Extraction** reads a photo or pasted text of a day's sales and turns it into draft sales lines. **Guidance wording** turns restocking figures that Bodega has already calculated into short sentences. Neither one can save data or change a number by itself: every extracted value passes through the owner's review, and every AI sentence is checked against the calculated figures before it is shown.

## 1. What the AI does

| Feature | Input | Output | Who decides |
|---|---|---|---|
| Extraction (FR-201 to FR-211) | A sanitized JPEG of a sales page, or pasted text with contact details masked | Lines of item name, quantity and unit price, each with a confidence score | The owner. Every draft is `NEEDS_VERIFICATION`; uncertain fields must be ticked or typed before **Confirm** works. |
| Guidance wording (FR-501 to FR-505) | Item names and calculated figures only: suggested quantity, average, trend, change % | One short sentence per item | The grounding check. Wording that names another item, states another number or uses words outside a closed vocabulary is withheld, and the same figures are shown as **Standard advice**. |

The AI never sees prices for guidance, past sales rows, the owner's identity, the access code or the original photo file.

## 2. Models and services

| Use | Service | Model | Setting |
|---|---|---|---|
| Extraction | Anthropic Messages API | `claude-sonnet-5-5` (Claude Sonnet 5.5) | `AI_EXTRACTION_MODEL` |
| Guidance wording | Anthropic Messages API | `claude-haiku-5-5` (Claude Haiku 5.5) | `AI_GUIDANCE_MODEL` |
| Local development and CI | `MockVisionModel`, `MockLLMService` | none: deterministic, free | `AI_PROVIDER=mock` |

`AI_PROVIDER=claude` plus `AI_API_KEY` selects the real models. Any other combination selects no provider, and the app works without AI: captures go to manual entry and advice is Standard advice. CI never calls a paid API.

**Why these models.** Extraction is a vision task on messy handwriting, where reading errors cost the owner time, so it uses the Sonnet tier (M3 9.2). Guidance wording is a short, constrained sentence over numbers Bodega already computed, so it uses the cheapest current tier, Haiku. At current list prices a capture costs about one US cent, and a guidance request a small fraction of a cent.

**Request settings, checked against the current API on 2026-12-03:**
- Both adapters use a strict tool (`record_sales`, `write_guidance`) with `tool_choice: auto` and a prompt that says to call it once. Current Claude models reject forced tool choice and non-default `temperature` with HTTP 400, so neither is sent. A reply without the tool call counts as invalid output.
- Extraction enables Anthropic's server-side refusal fallback (`fallbacks: "default"`, beta `server-side-fallback-2026-07-01`). If a safety classifier declines, the API retries on a fallback model; a final refusal ends in manual entry.
- The SDK's own retries are off (`max_retries=0`); Bodega controls retries itself (section 4).

## 3. How it works

The full flow is [Diagram 7, AI pipeline](architecture/07-ai-pipeline.mmd) in the design document. Code: `backend/app/privacy.py`, `vision.py`, `ingestion.py` (extraction); `llm.py`, `grounding.py`, `guidance.py` (guidance).

### 3.1 Before anything is sent (privacy)

- **Photos** are checked by their bytes (JPEG or PNG only, at most 10 MiB and 40 megapixels), then rebuilt from pixels: orientation applied, re-encoded as JPEG quality 85, long edge at most 2,048 px. EXIF (GPS, device, capture time), XMP, IPTC and ICC data are gone. Only this copy is stored and sent.
- **Text** is checked (1 to 5,000 characters; markup and control characters are rejected) and then masked: phone numbers and email addresses become `[removed]`. Only the masked text is stored and sent.
- The capture screen tells the owner, before upload, that names written in a photo are visible to the AI service (FR-214, M3 9.7 text).

Details and the provider's data terms: [privacy.md](privacy.md).

### 3.2 The extraction call

`InferenceService` calls the model with a 30-second hard deadline per attempt. A timeout, HTTP 429, 5xx, a network error or invalid output gets one retry after 1 second. Other 4xx errors and refusals are not retried. The model's output is validated with Pydantic against the same schema the tool declares; contact details the model transcribed are masked again.

### 3.3 Confidence bands and human verification

| Model confidence for a field | Band | What the owner sees |
|---|---|---|
| 0.85 or higher | HIGH | Prefilled, no warning |
| 0.60 to under 0.85 | MEDIUM | Prefilled, "Please verify" box that must be ticked |
| Present but no confidence | UNSCORED | Prefilled, "Please verify" |
| Under 0.60, or no value | LOW | Blank, "Could not read — enter value" |

- `overallConfidence` under 0.40, or no sales lines, rejects the page with retake guidance and an **Enter manually** option.
- Values outside the confirmation limits are cleared to LOW. Values that had to be rounded or cut are lowered from HIGH to MEDIUM.
- Even an all-HIGH draft is only a draft. Nothing reaches sales history until the owner presses **Confirm**, and the server checks again that every MEDIUM/UNSCORED field was verified and every LOW field filled.

### 3.4 Guidance wording and grounding (Diushen Cabrera)

- Bodega first calculates, per item, the average sold per logged day over the latest 7 logged days, the trend (UP, DOWN, STABLE) and the suggested quantity for the next 7 selling days. These figures are the facts. The AI only words them.
- `ClaudeLLMService` sends item names and those figures, one attempt, 15-second timeout, never retried (M3 SD-03).
- `grounding.py` checks every sentence before display: it must name only requested items, state only the calculated numbers, and use only a closed vocabulary of planning words plus the item name. Claims about prices, weather, competitors or guarantees fail because those words are not available. Wording over 150 words or above grade 8 readability is withheld (NFR-734).
- If the provider fails, times out or a sentence fails the check, the dashboard shows the same figures as labeled **Standard advice**. The source label tells the owner which one they are reading.

## 4. Failure handling

The rule: **an AI failure never blocks the owner and never shows an error page.**

| Failure | What happens | Owner sees | Test |
|---|---|---|---|
| No provider configured (no key) | No call is made | "We could not read this right now. You can type the sales below." with the photo or text beside the form | `test_resilience`, HTTP smoke stack |
| Timeout (30 s), 429, 5xx, network, invalid output | One retry after 1 s, then manual entry | Same message after at most about 61 s; the spinner says it can take up to a minute | `test_ingestion`, `test_resilience` (20 forced timeouts, 0 orphan rows) |
| Provider hangs | The 30 s deadline abandons the call; a 120 s sweep marks any stuck capture `AI_UNAVAILABLE`; a late result cannot overwrite it | Manual entry | `test_ingestion` (hung provider), `test_final_contract` |
| 4xx, refusal | No retry, manual entry | Same message | `test_ingestion` |
| Unreadable page (confidence < 0.40) or no lines | `REJECTED` | "We could not read this photo…" with **Retake** and **Enter manually** | AC-16, `test_ingestion` |
| Model reads a value wrongly | Not detectable by Bodega | The owner checks MEDIUM/LOW fields; HIGH fields are prefilled and editable | NFR-751 benchmark (section 6) |
| Storage down (photo) | 503, nothing created, no AI call | An error saying nothing was saved and to try again; text capture still works | `test_ingestion` |
| Guidance provider fails or wording ungrounded | Standard advice with the same figures | **Standard advice** label | `test_grounding`, `test_resilience` |

## 5. Privacy summary

- Sent for extraction: the sanitized photo or masked text, and fixed instructions. Sent for guidance: item names and calculated figures.
- Never sent: original files, metadata, contact details in text, prices (guidance), raw sales rows, the owner's identity, the access code.
- Anthropic's published API terms, checked 2026-12-03: no training on API inputs or outputs by default; deletion within 30 days, except inputs flagged for Usage Policy enforcement (up to 2 years). The account-specific checklist is in [privacy.md §3](privacy.md#3-provider-terms-nfr-716).
- Bodega keeps sanitized photos and masked text 30 days, then purges them (FR-215).

## 6. Evaluation

### 6.1 Automated tests (run on every commit in CI)

335 backend tests cover the AI paths (`test_vision_adapter`, `test_privacy`, `test_masking`, `test_invalid_inputs`, `test_ingestion`, `test_resilience`, `test_grounding`, `test_llm_provider`, `test_guidance_benchmark`, `test_benchmark_harness`, `test_vision_output_to_guidance`). Highlights:

| Check | Result |
|---|---|
| EXIF/GPS/device/time removed from what is stored and sent (FR-213) | Pass: the stored and sent bytes contain no metadata |
| Contact masking, 50-case NFR-717 set plus AC-19 and punctuation cases | 50 of 50 masked; sales numbers and ISO dates unchanged |
| Invalid inputs, 30-case NFR-714 set | 30 of 30 rejected server-side, no AI call |
| Forced provider timeouts (NFR-724) | 20 of 20 end in manual entry, 0 orphan rows |
| Model receives only sanitized or masked data | Pass (inspected in the mock's call log) |
| Guidance payload contains only names and figures (NFR-713) | Pass (payload inspected) |
| Claude extraction adapter, with a fake client: request shape (strict tool, `tool_choice: auto`, no `temperature`, refusal fallback), every SDK error mapped to retry or manual entry, refusals, replies without the tool call, schema-invalid output | 21 of 21 pass; every branch of the adapter covered |

### 6.2 Benchmark set (NFR-751, NFR-752)

The SRS asks for 30 photos (20 readable, 10 deliberately unreadable) and 20 text messages. No real sales-log photos collected with consent exist for this project, so the set is **synthetic** and generated by `backend/benchmarks/synthetic_set.py` (seed 425, deterministic, all values invented):

- **20 readable pages:** printed, handwriting-style (blue or black ink on lined paper, wavy baselines, slight rotation) and phone-photo style (rotated, uneven lighting, slight blur). 3 to 7 items per page, five line formats (`Bread 3 1.50`, `Bread 3 x 1.50`, `Bread - 3 @ 1.50`, `Bread: 3, $1.50`, `3 Bread 1.50`), half-units, some headers with dates, totals and a "Call Ana 809-555-0142" note that must not become a sale.
- **10 unreadable pages:** heavy blur, camera shake, near-black, overexposed, blank lined page, pure noise, tiny resolution, torn (only the margin left), smeared ink, near-zero contrast.
- **20 messages:** typical pasted sales texts with 10 phone numbers and emails in 7 formats, totals and chatter.

`benchmarks/extraction_benchmark.py` runs each item through the production code without a database: `sanitize_image` or `mask_text` → model → `apply_confidence_bands`, and scores:

- **NFR-751:** of the fields prefilled without a warning (HIGH), at least 95% equal the truth.
- **NFR-752:** at least 9 of 10 unreadable photos end with no draft rows (`REJECTED` or `AI_UNAVAILABLE`).
- Also reported: values prefilled correctly at any band, photo outcomes, slowest photo, and for messages whether every contact was masked before the model saw it and every sales line survived masking.

### 6.3 Results

| Run | Date | NFR-751 (HIGH precision) | NFR-752 (unreadable → no rows) | Text: contacts masked | Text: sales lines intact |
|---|---|---|---|---|---|
| Mock provider, synthetic set | 2026-12-03 | photos 6/80 (expected: the mock cannot read photos); text 159/161 = 98.8% | 0/10 (expected: the mock returns sample rows for every photo) | **10/10** | **53/53** |
| No provider, synthetic set | 2026-12-03 (test) | 0 fields prefilled | 30/30 photos `AI_UNAVAILABLE`, no rows | 10/10 | 53/53 |
| **Claude Sonnet 5.5, synthetic set** | **2026-12-05** | **293/293 = 100%** (text 157/157) | **10/10** | **10/10** | **53/53** |

What these runs prove: the harness, the privacy steps and the failure path work end to end; masking is correct on the whole message set. The mock rows show the harness does not flatter a model that cannot read: it fails NFR-751 and NFR-752 as it should. They say **nothing** about Claude's reading quality.

**Real-provider result (NFR-751, NFR-752, FR-201), 2026-12-05:** both targets met. Every one of the 293 fields Claude prefilled without a warning was correct, and all 10 unreadable photos were rejected with retake advice. All 20 readable photos ended as drafts needing some verification, and 307 of 324 expected values were prefilled correctly at any band; the rest were left for the owner to check or type. The slowest photo took 11.3 s. `scripts/live_ai_check.py` also passed (text, photo and guidance). To repeat the run:

```sh
cd backend
export AI_API_KEY=...            # an authorized key (privacy.md §3 checklist done)
python -m benchmarks.synthetic_set /tmp/bench
python -m benchmarks.extraction_benchmark /tmp/bench --provider claude
python ../scripts/live_ai_check.py
```

Raw output: mock and no-provider runs in [verification/ai-evaluation-2026-12-03.txt](verification/ai-evaluation-2026-12-03.txt); Claude runs in [verification/ai-evaluation-2026-12-05.txt](verification/ai-evaluation-2026-12-05.txt).

### 6.4 Guidance wording (NFR-753, Diushen Cabrera)

`benchmarks/guidance_benchmark.py` runs M2's 20 benchmark sales histories (each trend, the exact ±10% thresholds, exactly 7 logged days, irregular dates, fractional averages, an item that stopped selling, more items than the 150-word budget holds, labels with digits and accents, the largest allowed quantities). Every displayed sentence is re-checked independently of the engine.

| Run | Displayable | Ungrounded displayed | Target |
|---|---|---|---|
| Mock provider, 2026-12-03 | 20/20 | 0 | ≥ 80% displayable, 0 ungrounded |
| Claude Haiku 5.5, `tool_choice` auto, 2026-12-05 | 15/20 (75%): 5 provider-output failures | 0 | not met |
| **Claude Haiku 5.5, forced `write_guidance`, 2026-12-05 (two runs)** | **16/20 (80%) each** | **0** | **met** |

The "0 ungrounded displayed" half of NFR-753 does not depend on the provider: the grounding check runs on every sentence and is covered by `test_grounding.py`. The first Claude run missed the 80% target: 3 replies had no `write_guidance` call and 2 ran out of tokens while thinking. Claude Haiku 5.5 accepts a forced tool choice (Sonnet 5.5 and Opus 5.5 do not), so the adapter now names the tool for Haiku models (`llm.py` `tool_choice_for`); a forced call also skips thinking. After that change both runs had 0 provider failures and 16 of 20 displayable. The 4 misses per run are grounding rejections (a claim the figures do not support for an item with no trend yet, or a list over the word budget), and those items show Standard advice. **The margin is thin**: 80% is exactly the target, so prompt tuning for those two cases is a follow-up.

## 7. Known limitations

- **Guidance pass rate at the minimum.** Claude's wording is displayable for 80% of the benchmark histories, exactly NFR-753's target (section 6.4).
- **Synthetic benchmark.** The pages use one font with distortions, not many people's handwriting. Real pages have crossed-out lines, ditto marks, abbreviations and mixed languages. Results on this set are a reproducible check, not a guarantee for every shop.
- **Index-based scoring.** The benchmark compares the n-th extracted line with the n-th expected line. A model that skips one line is scored wrong for the lines after it. This makes the metric stricter, not looser.
- **Confidence is self-reported.** The bands rely on the model's own confidence. A confidently wrong HIGH value is prefilled without a warning; the owner can still edit it, and NFR-751 measures how often this happens.
- **Totals instead of unit prices.** When only a line total is written, the model divides it by the quantity and must report at most 0.7 confidence, so the owner verifies it. Rounding can still differ by a cent.
- **Masking is pattern-based.** `555 1234` (one space) and digit runs under 10 digits are deliberately not masked, to keep sales lines intact. Names in a photo are visible to the provider.
- **One currency, no units.** Prices are plain numbers; the model is not asked to convert currencies or units.
- **Latency.** Two slow attempts can take about a minute before manual entry appears.
- **Vendor dependency.** If Anthropic is unavailable, Bodega still works but without AI; switching providers means writing one adapter per feature.

## 8. Ethical considerations

**What happens when the AI is wrong.** This was the main design driver. Extraction can only propose: the owner confirms every capture, uncertain values must be ticked or typed, and the server enforces it. A wrong value the owner misses becomes a wrong sale, which the owner can delete in History. Guidance can only reword Bodega's own figures; anything it adds is blocked, and the figures themselves come from deterministic code that is tested separately.

**Over-reliance.** HIGH fields carry no warning, which is convenient but invites rubber-stamping. The review table shows the photo or text next to the form so checking is quick, and the benchmark measures how trustworthy HIGH really is (NFR-751 target 95%). Restocking advice says it is planning guidance based on sales, not a stock count, and tells the owner to check stock.

**Bias and fairness.** A vision model reads some handwriting, languages and paper conditions better than others. Owners with less common scripts, Spanish or mixed-language item names, or poor lighting may see more LOW fields and do more typing. Bodega does not penalize them: manual entry is always available and is the same flow. The synthetic set does not measure this; a real benchmark should include pages from different writers and both languages (future work).

**Privacy.** Photos are stripped of metadata, text is masked, the minimum is sent, and data is purged after 30 days. The owner is told before upload that names in a photo are visible to the AI service. The provider's terms were checked against NFR-716 (section 5), and production keeps AI off until the key's account owner confirms the account matches them.

**Transparency.** The owner always knows what came from AI: "Please verify" marks, a "Demo mode" notice for the mock, and a source label on advice (AI wording or Standard advice).

**Cost and access.** The app is fully usable with AI off, so a shop that cannot or does not want to use an AI service loses convenience, not function.

## 9. Requirements covered

| ID | What | Status | Evidence |
|---|---|---|---|
| FR-201 | AI extraction from photo or text | Delivered; real Claude checked 2026-12-05 | `ClaudeVisionModel`; mock in AC-03, AC-14 |
| FR-205, FR-210, FR-211 | Unreadable, rejected and failed captures fall back to manual entry | Delivered | AC-04, AC-16, AC-17, `test_resilience` |
| FR-206 to FR-209 | Confidence bands and verification | Delivered | AC-14, AC-15 |
| FR-212, FR-213 | Contact masking, metadata removal | Delivered | AC-19, `test_masking`, `test_privacy` |
| FR-214 | Privacy notice before upload | Delivered | `SalesCapture.test` |
| FR-501 to FR-505 | Guidance wording, grounding, Standard advice | Delivered; real Claude checked 2026-12-05 | `test_grounding`, `test_llm_provider`, `ResultsDashboard.test` |
| NFR-713 | Minimum data to the provider | Verified | `test_grounding`, `test_llm_provider` |
| NFR-714 | Invalid inputs rejected | Verified | `test_invalid_inputs` 30/30 |
| NFR-716 | Provider terms: no training, ≤ 30 days | Partly: published terms recorded and assessed; account checklist done 2026-12-05; policy-flagged inputs can be kept up to 2 years | [privacy.md §3](privacy.md#3-provider-terms-nfr-716) |
| NFR-717 | Masking accuracy | Verified | `test_masking` 50/50; benchmark messages 10/10 |
| NFR-722, NFR-724 | Works with no provider; timeouts leave no orphans | Verified | `test_resilience` |
| NFR-751 | ≥ 95% of HIGH fields correct | Met: 293/293 with Claude Sonnet 5.5 | section 6.3 |
| NFR-752 | ≥ 9/10 unreadable photos give no rows | Met: 10/10 | section 6.3 |
| NFR-753 | Guidance ≥ 80% displayable, 0 ungrounded | Met: 16/20 (80%), 0 ungrounded, with Claude Haiku 5.5 | section 6.4 |
