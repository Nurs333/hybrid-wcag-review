# What has actually been measured

## Browser-name regression

The included evaluation uses W3C ACT rule **23a2a8, Image has non-empty accessible name**. It includes all 18 fixtures in the pinned catalogue selection: eight expected passed, five failed, and five inapplicable. None is excluded because it is difficult or unsupported by a source-HTML heuristic.

The benchmark serves the unmodified HTML and two original source PNGs offline, at their original URLs in isolated browser contexts. All other requests are aborted. The input manifest contains SHA-256 hashes for HTML, assets, and the source catalogue. Labels live in `references.json`, which is read only after every prediction. Input or asset hash mismatches stop the benchmark. Unknown/error outcomes count in the agreement denominator.

Recorded result: **18 matched / 18 cases**, zero unknown, Chromium **141.0.7390.37**. See `evaluation/act/report.json` for actual browser roles, name sources, and ignored reasons. The exact browser is tied to Playwright 1.56.0. Setting `ALTREVIEW_BROWSER` to another executable changes the tested browser and can change results.

For this atomic rule, an applicable image can satisfy the expectation by a non-empty name or presentation semantics. Programmatically hidden nodes are inapplicable. The application's per-node inspector calls excluded nodes inapplicable to its *exposed-name* check; the benchmark adapter distinguishes presentation from hidden applicability to compare the published ACT expectation. Both preserve the raw accessibility-tree evidence.

This is a public regression suite, not proof of unseen generalization. It does not test whether a description is accurate, whether decoration is intentional, whether chart data are complete, or whether a whole page meets WCAG. A present name is not a visual-quality pass.

## Software tests

The tests render real Chromium fixtures for title alternatives, hidden ARIA label references, CSS-generated link names, sibling versus descendant captions, missing names, decorative empty alt, filename alts, hidden capture budgeting, and complete bounded inventory. Streamlit AppTest exercises demo loading, filtering, inspection, and saved optional decisions. Additional tests cover output escaping, unknown evidence, private-address rejection, storage traversal, observation cache identity, and provider failure behavior.

Mocked observer and semantic-assessor tests verify integration contracts only. They do not measure model accuracy. Assessor coverage includes prompt input isolation, computed-name/context-aware caching, structural disagreement routing, partial/missing evidence, schema errors, batch checkpointing, continued processing after failures, report escaping, and Streamlit display without creating human labels. CI runs these tests and the pinned offline ACT fixtures without any API key or model download.

## Visual assistant

The local vision assistant is an experimental observation tool. It has no measured accessibility-classification accuracy in this rebuild. One successful inference only verifies loading, generation, parsing, and persistence; it does not establish description quality.

The context assessor is a newer, separate experiment: it first obtains a blind pixel-only observation, then compares that unverified observation with the captured alternative and page context in a separate text-only call, suggesting issue/pass/uncertain. The ACT name-only score and the older observer smoke test do not validate these judgments. The fixed human-review recommendation policy has not been shown to save review time or optimally allocate tasks. A model-suggested pass must not be counted as a verified semantic pass.

A future semantic benchmark should use independently labeled image-plus-page-context examples, keep a frozen test split separate from prompt development, report abstentions and false positives, and compare a structural baseline with any proposed semantic judge. Do not transplant the prototype's small synthetic or OpenAI scores onto this local observer.

### Local inference smoke test

`docs/observer-smoke.json` records a real CPU call using the pinned Qwen weights on a Breka cake image from the earlier capture investigation. It completed in 42.09 seconds with 77 output tokens. The scene broadly describes the cake, but the `visible_text` field invents object words such as "strawberry" and "plate" rather than transcribing printed text. This is a known failure, not a passing semantic test. No accessibility accuracy is claimed. Those text guesses are explicitly marked unverified in the UI.

### Context-assessor development smoke tests

[Recorded outputs](semantic-smoke.json) preserve two direct-assessment attempts and the subsequent blind-first attempts using the same pinned local Qwen weights on CPU. The matching illustration was suggested pass. The direct image-plus-alt call also suggested pass for an unrelated car description, inventing a car from the alternative. After separating blind visual observation from text comparison, the mismatched example was suggested uncertain and recommended for human review, rather than silently passed. This is an abstention, not a correctly classified issue.

The blind scene description identified mountains and a sun, but its text-label guesses were hallucinated; the comparison also made unsupported claims about a blank/abstract image and produced some incomplete phrases at length limits. The model's taxonomy and explanation are not verified just because JSON validates. These two reused demo cases informed development, have descriptive headings, and establish no independent accuracy or generalization score.

An earlier 120-second comparison attempt ended with incomplete JSON. The previous explanation-based comparison contract used a shorter response schema, a 320-token budget, and a 180-second generation allowance; the pixel-only observer retains its original limits. Software tests validate failure handling, not reliable semantic judgment.

## Compact decision experiment

Two public [W3C ACT descriptive-name examples (qt1vmo)](https://www.w3.org/WAI/standards-guidelines/act/rules/qt1vmo/#test-cases) use the same W3C logo with matching or misleading alternative names. We reproduced those two simple image elements using the pinned logo asset and captured identical pixels for both. The observer recognized W3C in both cases. Four comparison designs were tried on these same development examples:

| Comparison design | W3C logo (expected pass) | ERCIM logo (expected issue) |
| --- | --- | --- |
| Original explanation-based prompt | pass | pass |
| Shorter prompt, explanation-based output | invalid JSON | invalid JSON |
| Decision only, full context | uncertain | uncertain |
| Decision only, compact input (current) | pass | issue |

The compact prompt reduces the comparison output budget from 320 to 40 tokens and supplies selected context in place of raw markup and duplicated names. These are two reused development cases, not an independent accuracy benchmark. A decision-only output removes the model's generated explanation; the independent observation, computed browser names, exact input and review recommendation remain visible. See [recorded results](compact-decision-smoke.json). This change does not establish performance on functional, decorative or complex images.
