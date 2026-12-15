# Experimental description assessment

## What changed

AltReview can request a two-stage contextual judgment from the existing pretrained local Qwen3-VL-2B model: a blind pixel-only observation followed by a separate text-only comparison with the alternative and page context. The earlier pixel-only observer remains available. This is inference with a new task instruction, not training or fine-tuning.

1. Scan a page and capture images.
2. Click **Assess captured images with local Qwen**, or assess a selected image.
3. Inspect the suggested issue/pass/uncertain decision, independent visual observation, comparison inputs, and review recommendation. Older saved explanation-based assessments remain readable.
4. Optionally record your own judgment separately. A model suggestion never counts as a human label.

Assessment includes all captured images within the requested budget, regardless of whether their alt is missing, generic, descriptive, or already flagged by a naming check. Images without screenshots retain browser evidence but get no semantic suggestion. Capturing 12 of 100 images does not provide semantic coverage of the other 88.

## Input and output

The visual stage sees only the screenshot. The comparison stage sees that unverified observation, visible text and observation limitations, the computed image name, caption, local heading/text, and enclosing control name and role. Raw alt, title/ARIA attributes and markup are available for inspection in the browser record. The stages reuse the same pretrained weights; there is no new training. Each field has an explicit length limit. Nearby context was already bounded during capture; material elsewhere on the page may be absent. The input records that limitation and any additional assessor-side truncation.

It never receives a reference label, a saved human decision, previous model notes, or the rule engine's finding list. Captured names and control ignored states remain browser evidence; the model is asked to judge semantic adequacy, not recompute DOM facts.

The output rubric is:

| Suggestion | Meaning within the captured evidence |
|---|---|
| issue | A specific material omission or misleading alternative is supported by the image and context. |
| pass | Relevant information or function appears conveyed by the alternative or equivalent available text. This remains a fallible model suggestion. |
| uncertain | Purpose, relevant content, legibility, or sufficient context could not be established. |

The compact prompt asks whether the relevant subject or function is conveyed, and permits equivalent surrounding text and uncertainty. It emits only a decision. Decorative and redundant image handling, functional images, and other categories still require broader evaluation.

## Human-review recommendation

The application preserves the raw model response and applies a simple fixed policy:

- Partial capture, additional input truncation: effective suggestion is uncertain.
- Model pass with missing browser image-name evidence or an existing naming finding: effective suggestion is uncertain; preserve the browser finding.
- Effective issue or uncertain, or any structural finding: human review recommended.
- Effective pass without a structural finding: no escalation under this heuristic. Users can still review it, and it is not certified correct.

This policy recommends review; it does not assign a reviewer, guarantee every case is reviewed, or optimize cost/quality/time. Model-reported certainty is not treated as a calibrated probability.

## Reproducibility and failure handling

`semantic.py` pins the instruction version and validates a constrained JSON schema. It uses the same pinned model revision as `vision.py`, up to 262,144 visual pixels and 256 new tokens in the blind observer, and up to 40 new tokens in the text-only comparison. Comparison generation has a 60-second limit (the observer has 120 seconds) checked between decoding steps after model loading; loading is not bounded by it. Slow or truncated generations can fail validation. Errors remain unresolved and retriable, rather than becoming pass or triggering an API fallback.

Successful outputs retain the independent observation and its provenance, exact consumed context, pixel/context hashes, prompt version/hash, model/revision, decoding settings, runtime device, output token count, and request elapsed time. The comparison request time includes the visual stage when it was not cached; each stage also retains its own usage/cache status. Only matching successful assessments are reused. The observer uses a separate cache because it intentionally sees no alternative/context. An alt edit reuses matching pixel-only observations. If it changes the computed accessible name, it invalidates the comparison cache.

Run the interface or use:

```bash
python -m altreview demo
python -m altreview assess runs/v2/SCAN_ID/scan.json --limit 12
python -m altreview export runs/v2/SCAN_ID/scan.json report.html
```

## What is and is not established

Software tests check input boundaries, cache invalidation, failure behavior, review routing, persistence, exports, and interface behavior using mocked model outputs. They do not establish that Qwen's semantic decisions are accurate.

The existing 18-case ACT result measures an atomic browser naming rule, not this feature. The model can hallucinate visible text, misunderstand purpose, follow malicious instructions in page content despite the prompt, overlook equivalent content outside the capture, or pass a misleading description. No whole-page score or compliance claim is produced.

The next evaluation should use independently labeled image-plus-context cases and a frozen test set, compare structural-only, model-assisted, and human-review approaches, and report false alarms, missed issues, abstention, coverage, latency, and review time. Prompt development and small demo examples must remain separate from that final evaluation.

## Explaining this version

The browser establishes image/control naming facts. An explicit local-model request first describes pixels without the alternative, then compares those observations with the alternative and local context, producing a decision-only experimental suggestion with the input evidence visible alongside it. A fixed conservative policy recommends human review for issues, uncertainty, and conflicts; a person can record an independent decision. The model uses pretrained weights, has not been validated as a semantic accessibility classifier, and does not optimize allocation.

The earlier interview workbook describes the pixel-only observer version. For the new semantic feature, use this document and the current `semantic.py`, `vision.py`, and `ui.py` as the source of truth.

## Observed development failures

The [runtime notes](semantic-smoke.json) retain both approaches. A direct image-plus-alt call accepted a deliberately unrelated alternative. The blind-first comparison moved that example to uncertain/human review, but still produced imperfect reasoning. The observer also guessed printed words that were not in the illustration. These reused demo examples guide debugging; they do not validate accuracy. Consult the current evaluation notes before making any performance claim.

The current [compact decision experiment](evaluation.md#compact-decision-experiment) compares the same two labeled W3C logo examples across prompt and output designs; the cases were used for development.
