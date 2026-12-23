# Watermarking subsystem (PhishMark-ML)

Purpose: **provenance** for emails produced by our own controlled
AI-generation pipeline, and **detection** research against those marks.

Scope boundary (explicit non-goals):

- NOT for bypassing security systems
- NOT for hiding malicious activity
- NOT for evading detection
- NOT for manipulating real users
- NOT for covert deployment

The watermark exists so researchers can verify that a given email came from
our pipeline, recover provenance metadata, and study detectability.

## Layout

```
watermark/
├── generator/
│   ├── __init__.py
│   └── embedder.py      — KGW embedder + hash signature encoder
├── detector/
│   ├── __init__.py
│   └── detector.py      — KGW detector (Z-test)
├── README.md            — this file
└── __init__.py          — package root
```

## Algorithms

### KGW (Kirchenbauer et al. 2023)

- **Green-list/red-list partitioning**: vocabulary split by context-dependent hash
- **Embedding**: replaces red-list words with green-list synonyms from paraphrase sets (~45 groups)
- **Detection**: Z-test on green-token fraction
- **Parameters**: gamma=0.5, delta=2.0, context_window=1

### Hash signature (U+200B encoding)

- **Embedding**: encodes pipeline metadata hash as zero-width spaces at sentence boundaries
- **Detection**: counts ZWC occurrences; >=3 indicates watermark presence
- **Advantage**: survives word-level perturbations (signature is in whitespace, not content)

## Performance (template-based generation, Phase 2F validated)

| Metric | KGW Z-test | Hash signature | Dual-layer (OR) |
|--------|------------|----------------|-----------------|
| Detection rate | 2.6% | 20.3% | 20.3% |
| False positive rate | 3.1% | 0.0% | ~0% |
| Verdict | **FAIL** | **CONDITIONAL** | **CONDITIONAL** |

**Phase 2F verdict**: The watermark system is **not sufficiently reliable**
for provenance verification in the research framework. KGW performs at chance
level for template text. The hash signature has zero FPR but only 20%
detection. See `docs/PHASE_2F_WATERMARK_VALIDATION.md` for full analysis.

## Usage

```python
from watermark.generator.embedder import WatermarkEmbedder

embedder = WatermarkEmbedder(
    secret_key="phishmark-ml-research-2026",
    gamma=0.5,
    delta=2.0,
    context_window=1,
)

result = embedder.embed_with_result(text, metadata)
watermarked_text = result.text
```

```python
from watermark.detector.detector import WatermarkDetector

detector = WatermarkDetector(
    secret_key="phishmark-ml-research-2026",
    gamma=0.5,
)

detection = detector.detect(text)
print(f"Detected: {detection.detected}, Z: {detection.z_score:.2f}")
```

## Design docs

- `docs/WATERMARK_DESIGN.md` — original design specification
- `docs/WATERMARK_ALGORITHM_SELECTION.md` — algorithm comparison and KGW selection
- `docs/CONTROLLED_GENERATION_PROTOCOL.md` — generation protocol with safety constraints
- `docs/PHASE_2E_AI_DATASET_REPORT.md` — generation and audit results
- `docs/WATERMARK_DATASET_PLAN.md` — controlled watermark experiment plan
