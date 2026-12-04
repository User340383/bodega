# 5. AI feature

*Draft for the final report (M6_<TeamName>_Final_Report.pdf), Section 5. Author: José Javier Otazu, with Diushen Cabrera (guidance and grounding). Full details are in [docs/ai-feature.md](../ai-feature.md) and [docs/privacy.md](../privacy.md).*

## 5.1 How it works

Bodega uses Anthropic's Claude in two places, and in neither can the AI change the data on its own.

1. **Reading sales (extraction).** The owner photographs a handwritten sales page or pastes a text message. Before anything leaves the server, the photo is rebuilt from its pixels with all metadata (GPS, device, time) removed, and phone numbers and emails in text are replaced with `[removed]`. Claude Sonnet 5.5 returns each line's item, quantity and unit price with a confidence score through a strict tool schema. Bodega sorts every field into a band: HIGH is prefilled, MEDIUM must be ticked as checked, LOW is left blank to type. Nothing is saved until the owner confirms, and the server re-checks that every uncertain field was verified.
2. **Wording restocking advice (guidance).** Bodega calculates each item's 7-day average, trend and suggested stock itself. Claude Haiku 5.5 only turns these figures into a sentence. A grounding check then rejects any sentence that names another item, states another number, or uses words outside a closed planning vocabulary. Rejected or failed wording is replaced by the same figures labeled **Standard advice**.

**Failing safely.** No key, a timeout (30 s, one retry), a provider error or a refusal all lead to the same place: a manual-entry form next to the photo or text, never an error page. A page that is too unreadable is rejected with retake advice. Guidance failures show Standard advice. This is tested with forced failures (20 of 20 timeouts end in manual entry with no orphan data) and by the HTTP smoke test, which runs a backend with no AI provider.

## 5.2 How well it performs

| Measure | Target | Result |
|---|---|---|
| Contact masking, 50-case set (NFR-717) | all masked, sales kept | 50/50 |
| Contacts in the 20-message benchmark masked before the model | all | 10/10, and 53/53 sales lines intact |
| Invalid inputs rejected without an AI call (NFR-714) | 30/30 | 30/30 |
| Guidance never displays ungrounded wording (NFR-753) | 0 | 0, enforced on every sentence and tested |
| HIGH-band fields correct with Claude (NFR-751) | ≥ 95% | **Not measured** |
| Unreadable photos give no rows with Claude (NFR-752) | ≥ 9 of 10 | **Not measured** |
| Guidance displayable with Claude (NFR-753) | ≥ 80% | **Not measured** |

The reading-quality targets could not be measured because the team had no authorized Anthropic API key when the evaluation was run. The team prepared everything else. A deterministic, SRS-sized benchmark set (20 readable and 10 unreadable synthetic photos, 20 messages) and the scoring harness are in the repository and tested. A mock run shows that the harness fails a model that cannot read, as it should. With a key, one command produces the Claude numbers for about US$1. In production, `AI_PROVIDER` is set to `claude`, and the AI turns on as soon as the key is added as a Render secret (deployment guide §13).

## 5.3 Limitations

- Claude's reading accuracy and wording pass rate are unmeasured on this project.
- The benchmark pages are synthetic: one font with distortions, not real handwriting from many writers.
- Confidence scores are the model's own. A confidently wrong value is prefilled without a warning, although the owner can still edit it.
- Masking is pattern-based. A few number formats are deliberately left alone to keep sales lines intact, and names written in a photo are visible to the provider.
- Two slow attempts can take about a minute before manual entry appears.

## 5.4 Ethical considerations the team addressed

- **When the AI is wrong:** extraction only proposes and the owner decides. Guidance can only reword figures that Bodega calculated and tested itself.
- **Privacy:** metadata removal, contact masking, minimal payloads, 30-day purge, and a notice before upload. Anthropic's published API terms were checked against NFR-716: no training on API data by default, deletion within 30 days, except inputs flagged for policy enforcement. The key's account owner confirms the account matches before AI is switched on.
- **Bias:** handwriting, language and lighting affect reading quality, so some owners will type more. Manual entry is the same flow and always available. The synthetic set cannot measure this; a real multi-writer, bilingual benchmark is the first item in Section 8.
- **Transparency and over-reliance:** "Please verify" marks, a demo-mode notice, and a source label on every piece of advice. Advice is framed as planning guidance, not a stock count.
- **Access:** the app is fully usable with AI off.
