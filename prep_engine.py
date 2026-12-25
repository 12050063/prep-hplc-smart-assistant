"""Waters 2489 / FractionLynx & Gilson RP-Prep HPLC Smart Assistant.

All data are anonymized physics-based simulations modeled on standard preparative
HPLC workflows (no confidential company sample codes or experimental records).

Three simple, transparent modules (easy to explain with C arrays/loops/if-else!):
  1. recommend_method(): 2-min LC-MS -> recommended prep gradient & FC window.
  2. process_and_cut():  smooth -> baseline correction -> peak/slope cut -> 16.3 s
                         collector delay compensation -> tube filling (80% max).
  3. train_peak_classifier(): 6 interpretable peak features -> compare LogisticRegression,
                         DecisionTree, RandomForest (5-fold CV, Macro-F1, ablation).
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "outputs"

CLASSES = ["normal", "overload", "shoulder", "solvent"]
CLASS_ZH = {
    "normal": "正常单峰",
    "overload": "过载平头峰",
    "shoulder": "肩峰/双峰重叠",
    "solvent": "溶剂峰/杂质干扰",
}
FEATURE_COLS = [
    "peak_height",
    "peak_width_min",
    "flat_top_ratio",
    "asymmetry",
    "valley_depth_ratio",
    "rt_pos_ratio",
]


# ---------------------------------------------------------------------------
# Module 1: 2-min LC-MS -> Prep Method Recommendation (transparent rules)
# ---------------------------------------------------------------------------
def recommend_method(
    lc_rt: float = 1.05,
    imp_rt: float = 1.26,
    purity_pct: float = 87.0,
    acid: str = "FA",
    flow_ml_min: float = 15.0,
    delay_sec: float = 16.3,
    tube_vol_ml: float = 15.0,
    max_fill_pct: float = 80.0,
) -> dict:
    """Map a 2-minute analytical LC-MS run to a prep HPLC gradient & tube plan."""
    # Map 2-min analytical RT roughly to organic fraction B% where compound elutes.
    est_b = float(np.clip(10.0 + lc_rt * 42.0, 12.0, 90.0))
    gap = abs(imp_rt - lc_rt)

    # Tighter gap or lower purity -> narrower gradient window & slightly longer run.
    if gap < 0.15 or purity_pct < 75.0:
        half_span = 17.5
        grad_time = 18.0
    else:
        half_span = 22.5
        grad_time = 15.0

    begin_b = int(np.clip(round((est_b - half_span) / 5.0) * 5, 5, 80))
    end_b = int(np.clip(round((est_b + half_span) / 5.0) * 5, begin_b + 15, 95))

    # Max liquid volume per tube (e.g. 15 mL * 80% = 12 mL -> 48 s at 15 mL/min).
    usable_ml = tube_vol_ml * (max_fill_pct / 100.0)
    max_tube_sec = usable_ml / max(flow_ml_min, 1.0) * 60.0

    # Estimated prep RT ~ middle of gradient + delay time.
    fc_start = round(max(2.0, grad_time * 0.18), 1)
    fc_stop = round(grad_time, 1)
    delay_min = round(delay_sec / 60.0, 3)

    return {
        "input": {
            "lc_rt": lc_rt,
            "imp_rt": imp_rt,
            "purity_pct": purity_pct,
            "acid": acid,
            "flow_ml_min": flow_ml_min,
            "delay_sec": delay_sec,
        },
        "method_name": f"{int(flow_ml_min)}ml_{int(grad_time)}mins_{begin_b}-{end_b}_{acid}",
        "begin_b": begin_b,
        "end_b": end_b,
        "gradient_time_min": grad_time,
        "flow_ml_min": flow_ml_min,
        "wave1_nm": 214,
        "wave2_nm": 254,
        "level_mv": 30 if purity_pct < 75 else 60,
        "fc_start_min": fc_start,
        "fc_stop_min": fc_stop,
        "delay_sec": delay_sec,
        "delay_min": delay_min,
        "usable_tube_ml": round(usable_ml, 1),
        "max_tube_sec": round(max_tube_sec, 1),
        "note": (
            "杂质贴得很近，已自动收窄梯度并延长至 18 分钟"
            if grad_time == 18.0
            else "主峰与杂峰距离尚可，推荐常规 15 分钟梯度"
        ),
    }


# ---------------------------------------------------------------------------
# Module 2: Signal processing, baseline subtraction & auto fraction cutting
# ---------------------------------------------------------------------------
def moving_average(y: np.ndarray, window: int = 7) -> np.ndarray:
    """Simple sliding-window filter (easy to write in C with a loop!)."""
    w = max(1, int(window))
    if w == 1:
        return y.copy()
    kernel = np.ones(w) / w
    return np.convolve(y, kernel, mode="same")


def linear_baseline(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Estimate drifting baseline using first 8% and last 8% quiet regions."""
    n = len(t)
    k = max(5, int(n * 0.08))
    y_left = float(np.median(y[:k]))
    y_right = float(np.median(y[-k:]))
    t_left = float(np.median(t[:k]))
    t_right = float(np.median(t[-k:]))
    slope = (y_right - y_left) / max(t_right - t_left, 1e-6)
    return y_left + slope * (t - t_left)


def make_scenario(kind: str, seed: int = 42) -> dict:
    """Generate one anonymized 15-min preparative UV chromatogram (214/254 nm)."""
    rng = np.random.default_rng(seed)
    t = np.linspace(0.0, 15.0, 600)  # 0.025 min (1.5 s) per point
    noise = rng.normal(0.0, 0.018, size=len(t))

    target_true = np.zeros_like(t)
    impurity_true = np.zeros_like(t)
    baseline_true = np.zeros_like(t)
    # Dual-wavelength realistic traces modeled after Waters 2489 / DAD:
    #   254 nm: cleaner baseline, much smaller solvent front, strong on aromatic/conjugated peaks.
    #   214 nm: sees non-conjugated impurities & strong solvent front (often flat-top), drifts downward.
    target_214_scale = 1.15
    imp_214_scale = 1.45
    noise_214 = rng.normal(0.0, 0.022, size=len(t))
    baseline_214 = np.zeros_like(t)
    extra_214_only = np.zeros_like(t)

    if kind == "normal":
        target_true = 1.45 * np.exp(-0.5 * ((t - 8.20) / 0.24) ** 2)
        baseline_true = 0.02 + 0.001 * t
        baseline_214 = 0.06 - 0.003 * t
        target_214_scale = 0.85
        extra_214_only = 0.35 * np.exp(-0.5 * ((t - 2.35) / 0.18) ** 2)
        title = "正常单峰（254nm & 214nm 双通道）"
        desc = "典型单峰样本：254nm 很干净，214nm 前面多一个小溶剂峰；两通道主峰位置完全对齐。"
        fc_start = 2.0
    elif kind == "overload":
        # Wide high-load peak clipped at 2.5 AU detector saturation (just like real UV!).
        raw = 5.2 * np.exp(-0.5 * ((t - 9.75) / 0.34) ** 2)
        target_true = np.minimum(raw, 2.50)
        baseline_true = 0.02 + 0.001 * t
        baseline_214 = 0.05 - 0.002 * t
        target_214_scale = 1.20
        title = "过载平头峰（2.5 AU 顶平，需均分切多管）"
        desc = "上样量过大导致 254nm 和 214nm 都平顶饱和，单管 80%（12 mL）装不下，自动按时间分切多管。"
        fc_start = 2.0
    elif kind == "shoulder":
        target_true = 2.35 * np.exp(-0.5 * ((t - 11.85) / 0.25) ** 2)
        # Neighbor impurity eluting right behind the main peak (valley does not hit zero!)
        impurity_true = 0.72 * np.exp(-0.5 * ((t - 12.62) / 0.22) ** 2)
        baseline_true = 0.02 + 0.001 * t
        baseline_214 = 0.07 - 0.003 * t
        target_214_scale = 0.65
        imp_214_scale = 1.95
        title = "双峰 / 肩峰贴近（214nm 杂峰更显眼！）"
        desc = "主峰 11.85 min 在 254nm 更强，杂峰 12.62 min 在 214nm 响应更大——双波长对比一眼就能判断杂质在哪！"
        fc_start = 2.0
    elif kind in ("solvent", "solvent_drift"):
        # 254 nm sees target cleanly with tiny solvent bump; 214 nm has huge flat-top solvent front + drift!
        impurity_true = 0.28 * np.exp(-0.5 * ((t - 2.45) / 0.24) ** 2)
        target_true = 1.35 * np.exp(-0.5 * ((t - 9.55) / 0.26) ** 2)
        baseline_true = 0.03 - 0.002 * t
        baseline_214 = 0.36 - 0.020 * t  # downward drift like 214 nm LC trace
        target_214_scale = 0.72
        imp_214_scale = 12.0  # huge solvent front at 214 nm clipped at 2.5 AU
        extra_214_only = 1.15 * np.exp(-0.5 * ((t - 3.30) / 0.20) ** 2)
        title = "214nm 溶剂大峰 + 基线漂移（对比 254nm 更干净！）"
        desc = "就像你上班看到的双图：214nm 前面 2.45 min 溶剂峰顶平且基线下滑，而 254nm 上干净得多——切换触发波长立刻看到差距！"
        fc_start = 4.5
    else:
        raise ValueError(f"Unknown scenario: {kind}")

    y_raw_254 = np.maximum(0.0, target_true + impurity_true + baseline_true + noise)
    imp_214 = np.minimum(impurity_true * imp_214_scale + extra_214_only, 2.50)
    tgt_214 = np.minimum(target_true * target_214_scale, 2.50)
    y_raw_214 = np.minimum(2.50, np.maximum(0.0, tgt_214 + imp_214 + baseline_214 + noise_214))

    return {
        "kind": kind,
        "title": title,
        "desc": desc,
        "fc_start_default": fc_start,
        "t": [round(float(x), 3) for x in t],
        "y_raw": [round(float(x), 4) for x in y_raw_254],
        "y_raw_254": [round(float(x), 4) for x in y_raw_254],
        "y_raw_214": [round(float(x), 4) for x in y_raw_214],
        "target_true": [round(float(x), 4) for x in target_true],
        "impurity_true": [round(float(x), 4) for x in impurity_true],
        "target_true_214": [round(float(x), 4) for x in tgt_214],
        "impurity_true_214": [round(float(x), 4) for x in imp_214],
    }


def cut_fractions(
    t: np.ndarray,
    y_raw: np.ndarray,
    target_true: np.ndarray,
    impurity_true: np.ndarray,
    threshold: float = 0.12,
    use_baseline: bool = True,
    use_delay: bool = True,
    delay_sec: float = 16.3,
    fc_start: float = 2.0,
    max_tube_sec: float = 48.0,
) -> dict:
    """Detect peaks, split valleys, enforce max tube volume, apply 16.3s delay."""
    y_smooth = moving_average(y_raw, window=5)
    y_proc = y_smooth - linear_baseline(t, y_smooth) if use_baseline else y_smooth
    y_proc = np.maximum(0.0, y_proc)

    dt = float(t[1] - t[0])
    max_tube_min = max_tube_sec / 60.0
    delay_min = (delay_sec / 60.0) if use_delay else 0.0

    # State-machine peak cutting: threshold start/end + valley split + max-tube split.
    segments = []  # list of (t_uv_start, t_uv_end)
    in_peak = False
    seg_start = 0.0
    tube_start = 0.0
    dy = np.gradient(y_proc, dt)

    for i in range(1, len(t) - 1):
        if t[i] < fc_start:
            if in_peak:
                segments.append((tube_start, float(t[i])))
                in_peak = False
            continue

        if not in_peak:
            if y_proc[i] >= threshold:
                in_peak = True
                seg_start = float(t[i])
                tube_start = float(t[i])
        else:
            dur = float(t[i] - tube_start)
            # Local valley detection (derivative crosses from negative to positive above threshold).
            is_valley = (
                dy[i - 1] < -0.15
                and dy[i] >= -0.02
                and (t[i] - tube_start) >= 0.18
                and y_proc[i] < 0.75 * np.max(y_proc[max(0, i - 18) : i + 1])
            )
            if y_proc[i] < threshold * 0.85:
                if float(t[i] - seg_start) >= 0.08:
                    segments.append((tube_start, float(t[i])))
                in_peak = False
            elif is_valley or dur >= max_tube_min:
                segments.append((tube_start, float(t[i])))
                tube_start = float(t[i])

    if in_peak and float(t[-1] - tube_start) >= 0.08:
        segments.append((tube_start, float(t[-1])))

    # Evaluate actual collected mass at t_collect (accounting for true 16.3 s fluid travel!).
    # Physical truth: a valve opened at [t_cmd_s, t_cmd_e] actually collects analyte that passed
    # the UV cell at [t_cmd_s - 16.3s, t_cmd_e - 16.3s]!
    true_delay_min = 16.3 / 60.0
    tubes = []
    total_target = float(np.trapezoid(target_true, t)) + 1e-9
    collected_target_sum = 0.0
    collected_imp_sum = 0.0
    waste_tubes = 0

    for idx, (u_s, u_e) in enumerate(segments):
        # Valve command time sent to collector:
        cmd_s = u_s + delay_min
        cmd_e = u_e + delay_min
        # Actual UV-cell time window that ends up inside this tube:
        eff_s = cmd_s - true_delay_min
        eff_e = cmd_e - true_delay_min
        mask = (t >= eff_s) & (t <= eff_e)
        t_area = float(np.trapezoid(target_true[mask], t[mask])) if mask.sum() >= 2 else 0.0
        i_area = float(np.trapezoid(impurity_true[mask], t[mask])) if mask.sum() >= 2 else 0.0
        collected_target_sum += t_area
        collected_imp_sum += i_area
        purity = 100.0 * t_area / (t_area + i_area + 1e-9)
        if t_area / total_target < 0.03 and i_area > t_area:
            waste_tubes += 1
        tubes.append(
            {
                "tube": f"1#{idx + 1}",
                "uv_start": round(u_s, 2),
                "uv_end": round(u_e, 2),
                "cmd_start": round(cmd_s, 2),
                "cmd_end": round(cmd_e, 2),
                "recovery_pct": round(100.0 * t_area / total_target, 1),
                "purity_pct": round(purity, 1),
            }
        )

    total_rec = min(100.0, 100.0 * collected_target_sum / total_target)
    pooled_purity = (
        100.0 * collected_target_sum / (collected_target_sum + collected_imp_sum + 1e-9)
        if (collected_target_sum + collected_imp_sum) > 1e-6
        else 0.0
    )
    return {
        "n_tubes": len(tubes),
        "waste_tubes": waste_tubes,
        "total_recovery_pct": round(total_rec, 1),
        "pooled_purity_pct": round(pooled_purity, 1),
        "tubes": tubes,
        "y_proc": [round(float(x), 4) for x in y_proc],
    }


# ---------------------------------------------------------------------------
# Module 3: Interpretable Peak-Type Classifier (4 classes, 400 samples)
# ---------------------------------------------------------------------------
def extract_peak_features(t: np.ndarray, y: np.ndarray, rt_total: float = 15.0) -> dict[str, float]:
    """Extract 6 plain-language features from a cropped peak window."""
    y = np.maximum(0.0, y)
    peak_idx = int(np.argmax(y))
    height = float(y[peak_idx])
    if height < 1e-6:
        return {k: 0.0 for k in FEATURE_COLS}

    # Width at 10% peak height
    above10 = np.where(y >= 0.10 * height)[0]
    if len(above10) >= 2:
        left_i, right_i = int(above10[0]), int(above10[-1])
        width = float(t[right_i] - t[left_i])
        left_w = max(float(t[peak_idx] - t[left_i]), 1e-3)
        right_w = max(float(t[right_i] - t[peak_idx]), 1e-3)
        asym = right_w / left_w
    else:
        width, asym = 0.0, 1.0

    # Flat-top saturation ratio (fraction of points >= 97% of peak height)
    flat_ratio = float(np.sum(y >= 0.97 * height) / max(len(above10), 1))

    # Valley/shoulder score: check if there's a secondary local max after a dip
    norm = y / height
    valley_depth = 0.0
    for i in range(peak_idx + 3, len(y) - 3):
        if norm[i] < norm[i - 1] and norm[i] < norm[i + 1] and norm[i] > 0.05:
            after_max = float(np.max(norm[i:]))
            if after_max - norm[i] > 0.08:
                valley_depth = max(valley_depth, after_max - norm[i])
    # Also check left side secondary peak
    for i in range(3, max(3, peak_idx - 3)):
        if norm[i] < norm[i - 1] and norm[i] < norm[i + 1] and norm[i] > 0.05:
            before_max = float(np.max(norm[:i]))
            if before_max - norm[i] > 0.08:
                valley_depth = max(valley_depth, before_max - norm[i])

    return {
        "peak_height": round(height, 4),
        "peak_width_min": round(width, 4),
        "flat_top_ratio": round(flat_ratio, 4),
        "asymmetry": round(min(asym, 5.0), 4),
        "valley_depth_ratio": round(valley_depth, 4),
        "rt_pos_ratio": round(float(t[peak_idx] / rt_total), 4),
    }


def build_peak_dataset(n_per_class: int = 100, seed: int = 42) -> pd.DataFrame:
    """Generate 400 anonymized labeled peak windows modeled on real 2489 UV traces."""
    rng = np.random.default_rng(seed)
    t = np.linspace(0.0, 15.0, 450)
    rows = []

    for label in CLASSES:
        for idx in range(n_per_class):
            noise = rng.normal(0.0, 0.016, size=len(t))
            if label == "normal":
                center = rng.uniform(5.2, 13.0)
                amp = rng.uniform(0.6, 2.2)
                sig = rng.uniform(0.16, 0.30)
                y = amp * np.exp(-0.5 * ((t - center) / sig) ** 2)
            elif label == "overload":
                center = rng.uniform(5.5, 12.8)
                amp = rng.uniform(3.2, 6.2)
                sig = rng.uniform(0.24, 0.42)
                y = np.minimum(amp * np.exp(-0.5 * ((t - center) / sig) ** 2), 2.50)
            elif label == "shoulder":
                center = rng.uniform(5.8, 12.0)
                amp1 = rng.uniform(1.0, 2.35)
                sig1 = rng.uniform(0.18, 0.28)
                gap = rng.uniform(0.48, 0.92) * rng.choice([-1, 1])
                amp2 = rng.uniform(0.35, 1.15)
                sig2 = rng.uniform(0.16, 0.26)
                y = amp1 * np.exp(-0.5 * ((t - center) / sig1) ** 2) + amp2 * np.exp(
                    -0.5 * ((t - (center + gap)) / sig2) ** 2
                )
                y = np.minimum(y, 2.50)
            else:  # solvent front / early interference
                center = rng.uniform(1.6, 3.3)
                amp = rng.uniform(1.2, 4.5)
                sig = rng.uniform(0.18, 0.36)
                y = np.minimum(amp * np.exp(-0.5 * ((t - center) / sig) ** 2), 2.50)

            y_noisy = np.maximum(0.0, y + noise)
            feats = extract_peak_features(t, y_noisy, rt_total=15.0)
            feats["sample_id"] = f"{label[:3].upper()}_{idx:03d}"
            feats["label"] = label
            rows.append(feats)

    return pd.DataFrame(rows)


def train_and_evaluate_peaks() -> dict:
    df = build_peak_dataset(n_per_class=100, seed=42)
    X = df[FEATURE_COLS]
    y = df["label"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    models = {
        "LogisticReg": Pipeline([("scaler", StandardScaler()), ("m", LogisticRegression(max_iter=500))]),
        "DecisionTree": Pipeline([("m", DecisionTreeClassifier(max_depth=5, random_state=42))]),
        "RandomForest": Pipeline([("m", RandomForestClassifier(n_estimators=200, max_depth=6, random_state=42))]),
    }

    results = []
    fitted = {}
    for name, pipe in models.items():
        scores = cross_validate(pipe, X_train, y_train, cv=cv, scoring={"acc": "accuracy", "f1": "f1_macro"})
        pipe.fit(X_train, y_train)
        pred = pipe.predict(X_test)
        fitted[name] = (pipe, pred)
        results.append(
            {
                "model": name,
                "cv_acc_mean": round(float(scores["test_acc"].mean()), 4),
                "cv_acc_std": round(float(scores["test_acc"].std()), 4),
                "cv_f1_mean": round(float(scores["test_f1"].mean()), 4),
                "test_acc": round(float(accuracy_score(y_test, pred)), 4),
                "test_f1": round(float(f1_score(y_test, pred, average="macro")), 4),
            }
        )
        print(
            f"[clf] {name:12s} | CV F1={results[-1]['cv_f1_mean']:.4f} "
            f"| Test Acc={results[-1]['test_acc']:.4f} | Test Macro-F1={results[-1]['test_f1']:.4f}"
        )

    best_row = max(results, key=lambda r: r["cv_f1_mean"])
    best_name = best_row["model"]
    best_pipe, best_pred = fitted[best_name]
    cm = confusion_matrix(y_test, best_pred, labels=CLASSES).tolist()

    # Ablation: prove flat_top_ratio & valley_depth_ratio & rt_pos_ratio matter!
    ablation_sets = {
        "仅峰高 + 峰宽 (2维)": ["peak_height", "peak_width_min"],
        "+ 平头饱和度 (3维)": ["peak_height", "peak_width_min", "flat_top_ratio"],
        "+ 谷底深度 (4维)": ["peak_height", "peak_width_min", "flat_top_ratio", "valley_depth_ratio"],
        "全部 6 维特征": FEATURE_COLS,
    }
    ablation = []
    for label, cols in ablation_sets.items():
        m = RandomForestClassifier(n_estimators=200, max_depth=6, random_state=42)
        m.fit(X_train[cols], y_train)
        p = m.predict(X_test[cols])
        ablation.append(
            {
                "set": label,
                "n_features": len(cols),
                "test_acc": round(float(accuracy_score(y_test, p)), 4),
                "test_f1": round(float(f1_score(y_test, p, average="macro")), 4),
            }
        )
        print(f"[ablation] {label:20s} | Acc={ablation[-1]['test_acc']:.4f} | Macro-F1={ablation[-1]['test_f1']:.4f}")

    # Plot Confusion Matrix & Scenario Comparison
    fig, ax = plt.subplots(figsize=(5.6, 4.6), dpi=140)
    cm_arr = np.array(cm)
    im = ax.imshow(cm_arr, cmap="Teal" if "Teal" in plt.colormaps() else "Blues")
    ax.set_xticks(range(4))
    ax.set_yticks(range(4))
    short_labels = ["Normal", "Overload", "Shoulder", "Solvent"]
    ax.set_xticklabels(short_labels)
    ax.set_yticklabels(short_labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title(f"{best_name} Confusion Matrix (n=80 test peaks)", fontsize=11, fontweight="bold")
    for i in range(4):
        for j in range(4):
            ax.text(j, i, str(cm_arr[i, j]), ha="center", va="center", color="white" if cm_arr[i, j] > 10 else "#0f172a", fontweight="bold")
    plt.tight_layout()
    plt.savefig(OUT_DIR / "confusion_matrix.png", dpi=140)
    plt.close()

    return {
        "total_samples": int(len(df)),
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "best_model": best_name,
        "classes": CLASSES,
        "class_zh": CLASS_ZH,
        "models": results,
        "confusion_matrix": cm,
        "ablation": ablation,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Example recommendation (based on generic 1.05 min LC-MS example)
    rec = recommend_method(lc_rt=1.05, imp_rt=1.26, purity_pct=87.0, acid="FA", flow_ml_min=15.0, delay_sec=16.3)

    # 2. Generate 4 classic scenarios and compare WITH vs WITHOUT 16.3 s delay compensation!
    scenarios = {}
    delay_comparison = []
    for i, kind in enumerate(CLASSES):
        sc = make_scenario(kind, seed=100 + i)
        t_arr = np.array(sc["t"])
        # Evaluate 254 nm trace (clean) and 214 nm trace (strong solvent front + drift)
        y_arr = np.array(sc["y_raw_254"])
        y_214 = np.array(sc["y_raw_214"])
        tg_arr = np.array(sc["target_true"])
        im_arr = np.array(sc["impurity_true"])

        res_no_delay = cut_fractions(
            t_arr, y_arr, tg_arr, im_arr, threshold=0.12, use_baseline=True, use_delay=False, fc_start=sc["fc_start_default"]
        )
        res_with_delay = cut_fractions(
            t_arr, y_arr, tg_arr, im_arr, threshold=0.12, use_baseline=True, use_delay=True, fc_start=sc["fc_start_default"]
        )
        res_no_shield = cut_fractions(
            t_arr,
            y_214 if kind == "solvent" else y_arr,
            tg_arr,
            im_arr if kind != "solvent" else np.array(sc["impurity_true_214"]),
            threshold=0.12,
            use_baseline=False,
            use_delay=True,
            fc_start=0.5,
        )
        sc["with_delay"] = res_with_delay
        sc["no_delay"] = res_no_delay
        sc["no_shield"] = res_no_shield
        scenarios[kind] = sc

        delay_comparison.append(
            {
                "kind": kind,
                "title": CLASS_ZH[kind],
                "recovery_no_delay": res_no_delay["total_recovery_pct"],
                "recovery_with_delay": res_with_delay["total_recovery_pct"],
                "purity_with_delay": res_with_delay["pooled_purity_pct"],
                "tubes_with_delay": res_with_delay["n_tubes"],
                "waste_no_shield": res_no_shield["waste_tubes"],
                "waste_with_shield": res_with_delay["waste_tubes"],
            }
        )
        print(
            f"[cut] {kind:10s} | No 16.3s delay rec={res_no_delay['total_recovery_pct']:5.1f}% "
            f"-> With 16.3s delay rec={res_with_delay['total_recovery_pct']:5.1f}% | "
            f"purity={res_with_delay['pooled_purity_pct']:5.1f}% | tubes={res_with_delay['n_tubes']} | "
            f"waste(no-shield/shield)={res_no_shield['waste_tubes']}/{res_with_delay['waste_tubes']}"
        )

    # Save 4-panel overview plot (stacked 254nm & 214nm curves like Waters 2489!)
    fig, axes = plt.subplots(2, 2, figsize=(11.4, 6.6), dpi=140)
    for ax, kind in zip(axes.flat, CLASSES):
        sc = scenarios[kind]
        t_arr = np.array(sc["t"])
        ax.plot(t_arr, sc["y_raw_254"], color="#0f172a", lw=1.35, label="254 nm")
        ax.plot(t_arr, sc["y_raw_214"], color="#dc2626", lw=1.05, alpha=0.80, linestyle="--", label="214 nm")
        for idx, tb in enumerate(sc["with_delay"]["tubes"]):
            color = "#22c55e" if idx % 2 == 0 else "#a855f7"
            ax.axvspan(tb["uv_start"], tb["uv_end"], color=color, alpha=0.22)
        ax.set_title(f"{kind.capitalize()} (254/214nm | Rec={sc['with_delay']['total_recovery_pct']}%)", fontsize=10, fontweight="bold")
        ax.set_xlim(0, 15)
        ax.grid(alpha=0.2)
        ax.legend(fontsize=8, loc="upper right")
    plt.tight_layout()
    plt.savefig(OUT_DIR / "prep_scenarios.png", dpi=140)
    plt.close()

    # 3. Train peak-type classifier
    clf_summary = train_and_evaluate_peaks()

    bundle = {
        "default_recommendation": rec,
        "delay_comparison": delay_comparison,
        "scenarios": scenarios,
        "classifier": clf_summary,
    }
    (OUT_DIR / "assistant_data.json").write_text(
        json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\n[done] Saved data bundle -> {OUT_DIR / 'assistant_data.json'}")


if __name__ == "__main__":
    main()
