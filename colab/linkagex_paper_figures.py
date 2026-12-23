"""Generate research-paper figures from the frozen LinkageX evaluation report."""
from __future__ import annotations

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


STRATEGY_LABELS = {
    "identifier": "Identifier",
    "bm25": "BM25",
    "behaviour": "Behaviour",
    "communication": "Communication",
    "cascade_identifier_bm25": "Identifier→\nBM25",
    "cascade_identifier_behaviour_communication": "Identifier→\nBehaviour+Comm.",
    "multisignal_fusion_rrf": "Multi-signal\nRRF",
}
METRIC_COLUMNS = [
    ("Precision@10 [95% CI]", "Precision@10"),
    ("Recall@10 [95% CI]", "Recall@10"),
    ("MRR [95% CI]", "MRR"),
]
COMPARISON_LABELS = {
    "cascade_identifier_bm25 - identifier": "Cascade − Identifier",
    "cascade_identifier_behaviour_communication - cascade_identifier_bm25": "Behaviour+Comm. − Cascade",
    "multisignal_fusion_rrf - cascade_identifier_bm25": "RRF − Cascade",
}
METRIC_LABELS = {"precision@10": "Precision@10", "recall@10": "Recall@10", "mrr": "MRR"}


def _cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _table(report_text, marker):
    lines = report_text.splitlines()
    for index, line in enumerate(lines):
        if marker in line:
            headers = _cells(line)
            rows = []
            for row_line in lines[index + 2 :]:
                if not row_line.startswith("|"):
                    break
                rows.append(dict(zip(headers, _cells(row_line))))
            return rows
    raise ValueError(f"Table not found: {marker}")


def _mean_interval(value):
    match = re.fullmatch(
        r"(-?\d+(?:\.\d+)?)\s+\[(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\]",
        value.replace("**", "").strip(),
    )
    if not match:
        raise ValueError(f"Invalid mean interval: {value}")
    return tuple(float(item) for item in match.groups())


def _interval(value):
    match = re.fullmatch(r"\[(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\]", value.strip())
    if not match:
        raise ValueError(f"Invalid interval: {value}")
    return tuple(float(item) for item in match.groups())


def load_frozen_results(report_path):
    report_text = Path(report_path).read_text(encoding="utf-8")
    results = {
        "retrieval": _table(report_text, "| Strategy | Precision@10 [95% CI] |"),
        "campaign": _table(report_text, "| Strategy | Precision@10 cluster CI |"),
        "paired": _table(report_text, "| Comparison (A - B) |"),
        "clustering": _table(report_text, "| Variant | Predicted clusters |"),
    }
    expected = {"retrieval": 7, "campaign": 7, "paired": 9, "clustering": 2}
    for key, count in expected.items():
        if len(results[key]) != count:
            raise ValueError(f"Expected {count} {key} rows, found {len(results[key])}")
    return results


def _save(fig, output_path):
    output_path = Path(output_path)
    fig.savefig(output_path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return output_path


def _box(ax, x, y, width, height, text, facecolor="#eaf2f8"):
    patch = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.012,rounding_size=0.015",
        linewidth=1.2,
        edgecolor="#34495e",
        facecolor=facecolor,
    )
    ax.add_patch(patch)
    ax.text(x + width / 2, y + height / 2, text, ha="center", va="center", fontsize=9)


def _arrow(ax, start, end):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="->", linewidth=1.2, color="#34495e"))


def figure_provenance(output_path):
    fig, ax = plt.subplots(figsize=(13, 3.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    boxes = [
        (0.01, "Baseline dataset\n1,020 complaints"),
        (0.21, "AI-assisted design\ntransformation rules"),
        (0.41, "Deterministic code\nrecords + assigned labels"),
        (0.61, "Final synthetic dataset\n5,000 complaints"),
        (0.81, "Deterministic validation\n28 checks passed"),
    ]
    for x, text in boxes:
        _box(ax, x, 0.38, 0.16, 0.28, text)
    for index in range(len(boxes) - 1):
        _arrow(ax, (boxes[index][0] + 0.16, 0.52), (boxes[index + 1][0], 0.52))
    ax.text(0.5, 0.18, "Simplified schematic: AI-assisted design rules → deterministic record generation and label assignment; see methodology for full disclosure.", ha="center", fontsize=9)
    ax.set_title("Dataset construction and validation", fontsize=14, pad=12)
    return _save(fig, output_path)


def figure_protocol(output_path):
    fig, ax = plt.subplots(figsize=(13, 4.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    boxes = [
        (0.02, "Complaint-level\nfeatures"),
        (0.27, "Seven retrieval\nstrategies"),
        (0.52, "Metrics + bootstrap\nevaluation"),
        (0.77, "Benchmark-specific\nclaims"),
    ]
    for x, text in boxes:
        _box(ax, x, 0.62, 0.18, 0.22, text, "#eaf2f8")
    for index in range(len(boxes) - 1):
        _arrow(ax, (boxes[index][0] + 0.18, 0.73), (boxes[index + 1][0], 0.73))
    concepts = [
        (0.08, "Identifier association\n(evaluated)", "#e8f6e9"),
        (0.39, "Designed relationship\n(evaluated)", "#e8f6e9"),
        (0.70, "Investigative conclusion\n(not established)", "#fdeaea"),
    ]
    for x, text, color in concepts:
        _box(ax, x, 0.18, 0.22, 0.22, text, color)
    ax.text(0.5, 0.05, "Ground-truth fields are evaluation resources, never model features.", ha="center", fontsize=9)
    ax.set_title("Evaluation and interpretation boundaries", fontsize=14, pad=12)
    return _save(fig, output_path)


def figure_retrieval(results, output_path):
    rows = results["retrieval"]
    labels = [STRATEGY_LABELS[row["Strategy"]] for row in rows]
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    x = np.arange(len(rows))
    for ax, (column, title) in zip(axes, METRIC_COLUMNS):
        values = [_mean_interval(row[column]) for row in rows]
        means = np.array([value[0] for value in values])
        lows = np.array([value[1] for value in values])
        highs = np.array([value[2] for value in values])
        ax.bar(x, means, yerr=np.vstack([means - lows, highs - means]), capsize=3, color="#4c78a8")
        ax.set_xticks(x, labels, rotation=35, ha="right")
        ax.set_title(title)
        ax.set_ylim(0, max(highs) * 1.2)
        ax.grid(axis="y", alpha=0.2)
        for rect, mean in zip(ax.patches, means):
            ax.text(rect.get_x() + rect.get_width() / 2, rect.get_height() + 0.008, f"{mean:.3f}", ha="center", fontsize=7)
    fig.suptitle("Retrieval performance — final synthetic dataset", fontsize=15)
    fig.text(0.5, 0.01, "Mean with query-bootstrap 95% CI; 643 evaluated queries. Synthetic benchmark.", ha="center", fontsize=9)
    fig.tight_layout(rect=[0, 0.05, 1, 0.92])
    return _save(fig, output_path)


def figure_paired(results, output_path):
    rows = results["paired"]
    labels = [
        f"{COMPARISON_LABELS[row['Comparison (A - B)']]}\n{METRIC_LABELS[row['Metric']]}"
        for row in rows
    ]
    y = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(11, 7))
    all_values = []
    for index, row in enumerate(rows):
        mean, query_low, query_high = _mean_interval(row["Mean delta [query-bootstrap 95% CI]"])
        cluster_low, cluster_high = _interval(row["Cluster-bootstrap 95% CI"])
        all_values.extend([query_low, query_high, cluster_low, cluster_high])
        ax.hlines(index + 0.12, query_low, query_high, color="#4c78a8", linewidth=2)
        ax.plot(mean, index + 0.12, "o", color="#4c78a8", markersize=5)
        ax.hlines(index - 0.12, cluster_low, cluster_high, color="#f58518", linewidth=2)
        ax.plot(mean, index - 0.12, "s", color="#f58518", markersize=5)
    ax.axvline(0, color="#555555", linewidth=1, linestyle="--")
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel("Mean difference (A − B) with 95% intervals")
    ax.set_xlim(min(all_values) - 0.02, max(all_values) + 0.02)
    ax.grid(axis="x", alpha=0.2)
    ax.plot([], [], color="#4c78a8", marker="o", label="Query bootstrap")
    ax.plot([], [], color="#f58518", marker="s", label="Campaign-cluster bootstrap")
    ax.legend(loc="lower right")
    ax.set_title("Paired strategy differences — final synthetic dataset", fontsize=14)
    fig.text(0.5, 0.01, "Intervals excluding zero indicate a distinguishable difference on this synthetic benchmark.", ha="center", fontsize=9)
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    return _save(fig, output_path)


def figure_clustering(results, output_path):
    rows = results["clustering"]
    labels = [f"{row['Variant'].split(' (')[0]}\n{row['Predicted clusters']} clusters, {row['Noise']} noise" for row in rows]
    metrics = ["Pairwise precision", "Pairwise recall", "Pairwise F1"]
    x = np.arange(len(rows))
    width = 0.25
    fig, ax = plt.subplots(figsize=(9, 5))
    for index, metric in enumerate(metrics):
        values = [float(row[metric]) for row in rows]
        bars = ax.bar(x + (index - 1) * width, values, width, label=metric)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.02, f"{value:.4f}", ha="center", fontsize=8)
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 1.18)
    ax.set_ylabel("Score")
    ax.grid(axis="y", alpha=0.2)
    ax.legend()
    ax.set_title("Spatiotemporal clustering — 3,980-record frozen evaluation cohort", fontsize=14)
    fig.text(0.5, 0.01, "Frozen evaluation cohort: 3,980 records. Pairwise co-membership; proximity clusters are not campaign clusters.", ha="center", fontsize=9)
    fig.tight_layout(rect=[0, 0.05, 1, 1])
    return _save(fig, output_path)


def figure_unjudged(results, output_path):
    rows = results["retrieval"]
    labels = [STRATEGY_LABELS[row["Strategy"]] for row in rows]
    unjudged = [float(row["Avg unjudged retrieved"]) for row in rows]
    designated = [float(row["Avg confirmed-neg retrieved"]) for row in rows]
    x = np.arange(len(rows))
    width = 0.35
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.bar(x - width / 2, unjudged, width, label="Unjudged retrieved", color="#f58518")
    ax.bar(x + width / 2, designated, width, label="Designated non-relevant retrieved", color="#4c78a8")
    ax.set_xticks(x, labels, rotation=35, ha="right")
    ax.set_ylabel("Average items per query")
    ax.grid(axis="y", alpha=0.2)
    ax.legend()
    ax.set_title("Retrieved items under incomplete pairwise annotation", fontsize=14)
    fig.text(0.5, 0.01, "Unjudged items are not confirmed negatives; fixed-denominator Precision@10 gives them no relevance credit.", ha="center", fontsize=9)
    fig.tight_layout(rect=[0, 0.05, 1, 1])
    return _save(fig, output_path)


def generate_all(results, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    figures = {
        "figure_01_provenance.png": figure_provenance(output_dir / "figure_01_provenance.png"),
        "figure_02_protocol.png": figure_protocol(output_dir / "figure_02_protocol.png"),
        "figure_03_retrieval.png": figure_retrieval(results, output_dir / "figure_03_retrieval.png"),
        "figure_04_paired_differences.png": figure_paired(results, output_dir / "figure_04_paired_differences.png"),
        "figure_05_clustering.png": figure_clustering(results, output_dir / "figure_05_clustering.png"),
        "figure_06_unjudged.png": figure_unjudged(results, output_dir / "figure_06_unjudged.png"),
    }
    return figures
