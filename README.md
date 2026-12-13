# CAD-autoresearch — Autonomous Fan Engineering Research System

*Origins: Airfoil Self-Noise Classification with PyTorch (the preserved notebook below).*

**From NASA wind-tunnel data to a softmax classifier that predicts noise category — in one notebook.**

> **Project status — this notebook is the starting point, not the final product.**
> It is the original self-noise classification work, preserved intact. The
> repository has since been upgraded into **[`cad_autoresearch`](cad_autoresearch/README.md)**,
> an autonomous fan engineering research system: parametric CAD → independent
> evaluation → reproducible experiments → an AI research loop → human-approved
> final design. The classifier remains a standalone earlier component; its
> outputs are **not** used to evaluate new geometry. See
> [`PROJECT_MASTER.md`](PROJECT_MASTER.md) for the verified state and roadmap.

---

## Why Airfoil Noise?

When an airfoil slices through air, it makes noise. The physics determining *how much* noise depend on five parameters: frequency, angle of attack, chord length, flow velocity, and boundary-layer thickness. NASA measured these across 1,503 wind-tunnel runs at varying conditions.

Predicting noise category from these parameters is **multiclass classification** — the exact pattern needed to classify flow regimes (laminar, transitional, turbulent, separated) in morphing airfoil CFD. This project is the bridge from binary classification (employee attrition) to the multiclass problems that dominate aerodynamics ML.

---

## The Dataset: 1,503 Wind-Tunnel Runs, 5 Physical Parameters

The [UCI Airfoil Self-Noise dataset](https://archive.ics.uci.edu/dataset/291/airfoil+self+noise) (Brooks, Pope & Marcolini, NASA 1989):

| Feature | Physics | Unit | Range |
|---|---|---|---|
| frequency | Measurement frequency | Hz | 200–20,000 |
| attack-angle | Airfoil incidence | degrees | 0–22.2 |
| chord-length | Airfoil size | m | 0.0254–0.3048 |
| free-stream-velocity | Incoming flow speed | m/s | 31.7–71.3 |
| suction-side-displacement-thickness | Boundary layer thickness | m | 0.0003–0.0590 |

**Target**: Sound Pressure Level (dB) → discretized into **3 classes** via quantile binning:
- **Low noise** (≤ 33rd percentile)
- **Medium noise** (33rd–66th percentile)
- **High noise** (> 66th percentile)

---

## The Approach: Full PyTorch Softmax Workflow

```
UCI data → Bin target → Scale features → 70/15/15 split → Dataloader → Train → Evaluate → Predict
```

### Architecture: `AirfoilClassifier`

A lean 4-layer network (only 5 input features — no need for the heavier AttritionNet):

```
Input (5 aerodynamic features)
  → Linear(64) + BatchNorm1d + ReLU + Dropout(0.2)
  → Linear(32) + BatchNorm1d + ReLU + Dropout(0.2)
  → Linear(16) + BatchNorm1d + ReLU + Dropout(0.2)
  → Linear(3)   — one logit per noise category (NO softmax!)
```

- **No softmax** in the model — `CrossEntropyLoss` applies `LogSoftmax` internally for numerical stability
- **Kaiming init** gives ReLU layers the correct starting variance
- **Dropout (20%)** prevents overfitting on just 5 features

### The Critical Transition: Binary → Multiclass

| Concept | Binary (AttritionNet) | Multiclass (AirfoilClassifier) |
|---|---|---|
| Output dim | `Linear(32, 1)` | `Linear(16, 3)` |
| Loss | `BCEWithLogitsLoss()` | `CrossEntropyLoss()` |
| Target shape | `(N, 1)` float `[0.0, 1.0]` | `(N,)` long `tensor([0, 2, 1])` |
| Activation | Sigmoid (in loss) | LogSoftmax (in loss) |
| Inference prob | `torch.sigmoid(logits)` | `torch.softmax(logits, dim=1)` |
| Prediction | > 0.5 → class 1 | argmax → class k |

### Two Controlled Experiments

**Experiment A: Balanced Data**
Identical class sizes (quantile bins). Establishes the baseline — if the model can't learn with balanced data, something is wrong.

**Experiment B: Deliberate Imbalance**
Artificially drop 60% of High-noise samples (50/30/20 split). Compare:
- `CrossEntropyLoss()` — no class weighting
- `CrossEntropyLoss(weight=tensor([1.0, 1.0, 2.5]))` — upweights minority class
- Observe how class weights restore recall for the under-represented category — same lesson as Focal Loss in the attrition project, but generalized to K classes.

### Overfit Test: The Sanity Check

Before training the full model, verify it can memorize 10 samples:
```
Train on 10 samples, 200 epochs → ~100% accuracy
```
If it can't overfit, the model lacks capacity or the loss function is set up wrong. This catches shape mismatches (one-hot vs class indices) immediately.

---

## Project Structure

```
02_airfoil_noise_classification/
├── airfoil_classification.ipynb    # The entire pipeline in one notebook
├── project_spec.md                 # Detailed specification
├── README.md                       # This file
└── models/                         # Saved .pth checkpoints (generated at runtime)
```

---

## Quick Start

```bash
pip install torch pandas numpy scikit-learn matplotlib ucimlrepo
```

Then run `airfoil_classification.ipynb` top to bottom. The dataset auto-downloads via `ucimlrepo`.

---

## Expected Results

| Metric | Balanced | Imbalanced (no weights) | Imbalanced (weighted) |
|---|---|---|---|
| Accuracy | 55-70% | 50-60% | 52-62% |
| Macro F1 | 55-70% | 40-50% | 48-58% |
| Minority recall | ~60% | ~20% | ~50% |

Three classes from five features is genuinely hard — baseline random is 33%. The model won't approach 90% like the binary attrition task, which is the point: multiclass problems have lower signal-to-noise per class.

---

## What This Teaches That AttritionNet Didn't

- **Softmax**: converting K raw logits into a valid probability distribution
- **CrossEntropyLoss**: the multiclass generalization of binary cross-entropy
- **Target format**: class indices vs one-hot — the single most common bug in multiclass PyTorch
- **Per-class metrics**: evaluating each class independently, macro/micro/weighted averages
- **Class weights in multiclass**: `CrossEntropyLoss(weight=...)` — simpler than implementing FocalLoss for K classes, but same underlying principle
- **Probability calibration**: when your model says 90% confident, is it actually correct 90% of the time?

---

## Connection to Morphing Airfoil CFD

After this project, you'll be equipped to:

1. Take CFD outputs (velocity field, pressure, vorticity at sensor points)
2. Define discrete states (e.g., attached flow / separation onset / fully separated)
3. Train a softmax classifier mapping sensor readings → flow state
4. Extend to a proper reduced-order model (future lesson)

The softmax pattern scales from 3 classes to 10, 20, or 100 — the architecture and loss function are identical. Only the output dimension changes.

---

## Built With

- [PyTorch](https://pytorch.org/) — model, training loop, tensor operations
- [pandas](https://pandas.pydata.org/) — data wrangling and binning
- [scikit-learn](https://scikit-learn.org/) — `StandardScaler`, `train_test_split`, classification metrics
- [matplotlib](https://matplotlib.org/) — loss curves, confusion matrix, probability distributions
- [ucimlrepo](https://pypi.org/project/ucimlrepo/) — direct UCI dataset access

---

*Built as part of the softmax classification learning path — stepping from binary to multiclass toward CFD reduced-order models.*

---

## The upgrade: `cad_autoresearch` (main project)

[`cad_autoresearch/`](cad_autoresearch/README.md) is the **main project** in this
repository. The notebook above remains the original, self-contained learning
project; it is preserved unchanged and is not required to run the new system.

The upgrade path, milestone by milestone:

- **M1 — CAD foundation:** deterministic B0 fan geometry, FreeCAD validation,
  FCStd/STEP/STL/JSON/PNG exports, and reproducible geometry hashes.
- **M2 — Experiment engine:** machine-readable design space, config mutation,
  file-based experiment store with resume, replaceable evaluator protocol,
  OFAT campaigns that preserve failures, and a local dashboard prototype for
  running experiments and viewing CAD artifacts and process state.
- **M3 — 2D aerodynamics:** XFOIL-backed section evaluation in an isolated
  environment, per-station Reynolds numbers, angle-of-attack sweeps, validation
  cases, and explicit 2D-only limitations.
- **M4 — Full-fan CFD:** OpenFOAM 2412 in an isolated environment, steady MRF
  case generation, fan-curve metrics, convergence and mesh checks, and honest
  internal validation with no external fan curve claimed.
- **M5 — Research agent:** OpenCode API-backed, bounded hypotheses from
  experiment history with evidence, replay, guardrails, and no autonomous loop.
- **M6 — Autonomous campaigns:** budgeted, resumable loop with preserved
  failures, stop rules, and a valid-only best-candidate registry.
- **M7 — Final review:** baseline-vs-optimized report, FDM printability screening,
  a production live dashboard, and an explicit human approval gate.
- **Demo frontend:** a landing page explaining the loop and a live dashboard with
  an interactive 3D viewer for the actual generated CAD.

The classifier was a standalone component built and tested on its own before
the full system; it is not an evaluator of new geometry. The notebook, its data
flow, and the classification workflow remain unchanged.
