# AltReview

Image accessibility evidence from a real browser, with experimental local AI assessment of text alternatives.

AltReview opens a public page in Chromium, inventories its image elements, and reads the **actual computed accessible names** of images and enclosing links/buttons. It flags empty names, captures visible pixels, and exports a portable evidence report. It keeps structural checks separate from visual quality: a non-empty name can still be misleading, and an empty alt can be appropriate.

The **context assessor** first obtains a pixel-only description from local Qwen, then uses a separate text-only Qwen call to compare those independent observations with the alternative and relevant page context. It suggests **issue, pass, or uncertain**, using a decision-only response. Its independent observation and comparison inputs remain available. This is a working experimental feature, not a validated accessibility classifier. Browser findings, model suggestions, and human decisions remain separate.

![AltReview demo showing browser names, structural findings, capture coverage, and the evidence inspector](docs/media/demo.png)

## Run locally

Use Python **3.11 or 3.12**. On macOS, run these commands inside the downloaded or cloned project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m streamlit run app.py
```

If you use Conda, see [the migration commands](docs/migration.md).

Click **Try the built-in demo**. It requires no API key or model download. The demo includes a missing image name, an unnamed artwork link, a caption outside a link, a correctly named link, a title-based alternative, a decorative image, and a filename alt.

The previous `python -m streamlit run review_app.py` command also launches the new interface. Press **Control+C** in the terminal to stop it.

## How it works

1. Open one page at a fixed 1280 × 900 viewport; scroll a bounded distance to trigger some lazy loading.
2. Inventory up to **300** top-level `img`, `[role="img"]`, and `input[type="image"]` elements. Read DOM metadata and Chromium accessibility-tree evidence for all inventoried elements.
3. Check image and enclosing link/button names. Chromium resolves ARIA references, title alternatives, and descendant text. A caption outside a link does not automatically name that link.
4. Capture up to **12 visible images** by default, configurable to 50. Hidden and unsuccessful captures do not consume the successful screenshot budget. Name coverage and screenshot coverage are reported separately.
5. On an explicit click, assess one image or all captured images with **local Qwen**. The visual stage sees only pixels. A separate comparison stage sees those observations, the computed image name, caption, nearby text, and enclosing control name and role. The raw alt and markup remain visible for inspection. Descriptive alts and rule-flagged images are included. No reference answers or human labels are supplied. A separate pixel-only description mode remains available.
6. Export escaped, self-contained HTML or raw JSON with browser names, naming sources, capture hashes, timestamps, and optional model provenance. An optional personal decision is stored with that capture.

### What the results mean

| Result | Meaning |
|---|---|
| Image/control name missing | Chromium exposes a relevant image or link/button with an empty computed name. A structural finding. |
| Image/control name present | That atomic name check passed. Description quality has not been established. |
| Inapplicable | The browser excludes the node or exposes a role outside this particular name check. |
| Unknown | Browser evidence could not be collected. It is never counted as a pass. |
| Content not reviewed | Whether the alternative conveys the image's purpose remains unresolved. Applies even when a descriptive alt exists. |
| Model observations | Unverified scene description and visible text. These are assistance, not an accessibility verdict. |
| Model suggestion: issue / pass / uncertain | An experimental decision with the independent visual observation and input evidence. It is not a browser finding, human decision, or page-level result. |
| Human review recommended | A fixed conservative policy recommends review for model issues, uncertainty, or browser conflicts. It does not assign reviewers or optimize allocation. |

A filename or generic alt prompts content review rather than an automatic violation. Empty alt alone is not a failure. This tool does **not** award a page-level accessibility score or certify WCAG compliance.

## Local description assessment

```bash
source .venv/bin/activate
python -m pip install -r requirements-local.txt
python -m streamlit run app.py
```

After a scan, click **Assess captured images with local Qwen**, or choose an image and click **Assess this image and its alternative**. This runs a comparison automatically; you do not have to supply a human label first. The first use downloads roughly 4 GB from Hugging Face. Later runs reuse the weights and matching successful assessments. macOS uses MPS when available; CUDA and CPU are supported. CPU inference can be slow. No OpenAI fallback occurs.

The comparison stage suggests whether relevant information or function is conveyed, considering independent visual observations, computed names, and equivalent nearby text. Separating the stages limits direct alt priming of the visual description, but does not establish correctness. It must allow appropriate decorative/redundant empty alt and distinguish functional image naming from exhaustive visual description. It may still hallucinate, miss an issue, or misunderstand the page.

The effective suggestion becomes **uncertain** for partial captures or context exceeding the assessor's limits, and when a model pass conflicts with browser findings or lacks browser name evidence. The raw model answer is retained. Issues and uncertainty recommend human review; a suggested pass remains unverified and can be reviewed too. See [the task contract and limitations](docs/semantic-assessment.md).

The model is the **pretrained** `Qwen/Qwen3-VL-2B-Instruct`, pinned to revision `89644892e4d85e24eaac8bacfd4f463576704203`. This project does not train or fine-tune those weights. Visual processing is bounded to 262,144 pixels, with a 40-token decision budget (256 for pixel-only observations). The generation time limit is 60 seconds for comparisons (120 for observations) after loading, checked between decoding steps; model loading is outside that limit. Invalid or truncated output is an error and remains retriable.

The context assessor has **no established semantic-classification accuracy**. In a two-case development experiment on W3C's descriptive-name rule, the compact decision-only input corrected a missed mismatch. See the [evaluation notes](docs/evaluation.md#compact-decision-experiment). The visual stage can hallucinate, and those errors can propagate into the comparison. Its cache includes the independent observation and its provenance, plus the pixel hash, consumed context hash, model revision, prompt/schema, and decoding settings. Changing a computed name or other consumed context invalidates that assessment cache. Raw alt edits that leave the computed name unchanged can reuse the result. Human labels never enter the model input or cache key. Pixel-only descriptions deliberately use a separate cache and do not depend on alt text.

To request only a visual description, use **Optional visual assistant → Describe this image**. Unlike the context assessor, that mode never receives the alt or page HTML.

### Optional paid observations

```bash
python -m pip install -r requirements-openai.txt
read -s "OPENAI_API_KEY?Paste API key: "
export OPENAI_API_KEY
python -m streamlit run app.py
```

The `read` syntax above is for macOS's default **zsh**. Select **OpenAI · paid API**. Clicking the description button sends that captured image to OpenAI. The default model is `gpt-4.1-mini`; override it with `ALTREVIEW_OPENAI_MODEL`. No request runs automatically. Never commit a key; `.env` files are ignored and are not loaded automatically.

## Reproduce the checks

```bash
python -m unittest discover -s tests -v
python -m altreview benchmark
python -m altreview demo
python -m altreview scan https://example.com --captures 12
python -m altreview assess runs/v2/SCAN_ID/scan.json --limit 12
python -m altreview export runs/v2/SCAN_ID/scan.json report.html
```

The included W3C ACT **23a2a8** regression set contains **18 pinned cases**: 8 expected passed, 5 failed, and 5 inapplicable. Unaltered source HTML and the original image assets are served offline at their original URLs. Reference labels are loaded only after browser predictions. All cases remain in the denominator, including errors.

The recorded run matched **18/18 references** in Chromium 141.0.7390.37. This is agreement on **one atomic image-name rule**. It measures neither visual-description accuracy nor full WCAG conformance. The original API and local-model prototype scores do not apply to this rebuild. See [the measured report](evaluation/act/report.json) and [evaluation notes](docs/evaluation.md).

## Limits and data

- One top-level page snapshot, one Chromium version, one viewport. No site crawl, authenticated pages, iframe traversal, general SVG/canvas analysis, or arbitrary CSS background discovery. Explicit `[role="img"]` elements are included.
- Dynamic content, lazy loading beyond the bounded scroll, occlusion, animation, shadow DOM, and browser/assistive-technology differences can affect captures. A screenshot can include overlays. Capture errors and partial crops are retained.
- A missing image name is a browser-backed finding, not an exhaustive legal or WCAG determination. Name quality and whether hidden/decorative treatment is appropriate require context.
- This is a **local application**, not a hardened multi-tenant URL-fetching service. Public address validation rejects local/private destinations, but does not claim complete protection against DNS rebinding or every browser network mechanism. Do not expose it as an unrestricted public scanner.
- Scans and screenshots stay under ignored `runs/v2/`. They can contain page content and URLs. Local assessment and observation runs keep their image/context inputs on your computer after the initial weight download. The paid provider is available only for pixel-only observations and sends pixels on an explicit click.
- Runtime outputs from the old prototype are not imported. Existing files are not deleted. Scan a fresh page in this version.

## Why this replaces the prototype

The old pipeline let a small vision model judge DOM facts, combined structural checks with subjective visual judgments, and displayed broad pass/fail labels. That encouraged confident explanations unsupported by browser evidence. The rebuild narrows confirmed automatic findings to facts we can inspect, records actual naming sources, and makes unresolved content quality visible. The new context assessor adds a separately labeled semantic suggestion; it never replaces browser facts or presents model output as confirmed conformance.

The entire earlier implementation and experiments are preserved on [prototype-v5](https://github.com/Nurs333/hybrid-wcag-review/tree/prototype-v5). Historical public datasets are regression material, not evidence of unseen-model generalization.

## Layout

```text
altreview/       capture, browser checks, semantic assessment, visual notes, reports, UI, CLI
app.py           Streamlit entry point
review_app.py    compatible launcher
tests/          browser, UI, evidence, caching, and evaluation contracts
evaluation/act/ pinned source fixtures, references, and measured report
docs/           architecture and evaluation scope
```

Sources: [W3C image-name rule](https://www.w3.org/WAI/standards-guidelines/act/rules/23a2a8/), [W3C image decision tree](https://www.w3.org/WAI/tutorials/images/decision-tree/), [Chromium accessibility protocol](https://chromedevtools.github.io/devtools-protocol/tot/Accessibility/), [Qwen model card](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct). See [third-party notices](THIRD_PARTY.md).
