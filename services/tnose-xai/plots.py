"""Plot PNG untuk UI Laravel.

Semua plot ditulis ke ``storage/app/tnose/plots`` supaya view Blade bisa
menyajikannya langsung lewat ``asset('storage/...')``.

Plot yang dihasilkan:

* ``radar_<sample>.png`` - radar 10 sensor (z-score) satu sampel.
* ``fingerprint_<sample>.png`` - bar chart aroma fingerprint ala Colab, dikirim
  ke Gemini sebagai input vision.
* ``wheel_<sample>.png`` - intensitas kategori aroma roda aroma teh.
* ``pca_scatter.png`` - sebaran sampel pada 2 komponen PCA + posisi cluster.
* ``cluster_profile.png`` - radar profil rata-rata tiap cluster.
* ``importance.png`` - bar horizontal permutation importance.
* ``breakdown_<sample>.png`` - waterfall kontribusi Break Down.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import config  # noqa: E402
import models  # noqa: E402

_SENSOR_LABELS = {
    "MQ2": "MQ2",
    "MQ3": "MQ3",
    "MQ4": "MQ4",
    "MQ5": "MQ5",
    "MQ6": "MQ6",
    "MQ7": "MQ7",
    "MQ135": "MQ135",
    "MQ138": "MQ138",
    "TGS2602": "TGS2602",
    "TGS2620": "TGS2620",
}


def _labels() -> list[str]:
    return [_SENSOR_LABELS.get(s, s) for s in config.SENSORS]


def _close(fig: plt.Figure) -> None:
    plt.close(fig)


def _public_prefix() -> str:
    """Path plot relatif terhadap root public/, mis. 'tnose/plots/radar_x.png'."""
    public_root = config.PROJECT_ROOT / "storage" / "app" / "public"
    try:
        return config.PLOT_DIR.relative_to(public_root).as_posix()
    except ValueError:
        return f"tnose/plots"


def _save(fig: plt.Figure, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140, bbox_inches="tight", facecolor="white")
    _close(fig)
    return f"{_public_prefix()}/{path.name}"


def radar(bundle: models.ModelBundle, sample_id: str) -> str:
    index = bundle.sample_ids.index(sample_id)
    z = bundle.frame.iloc[index]
    values = [float(z[s]) for s in config.SENSORS]

    angles = np.linspace(0, 2 * np.pi, len(config.SENSORS), endpoint=False).tolist()
    values += values[:1]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw={"polar": True})
    ax.plot(angles, values, color="#0f766e", linewidth=2)
    ax.fill(angles, values, color="#14b8a6", alpha=0.25)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(_labels(), fontsize=9)
    ax.set_ylim(-3, 3)
    ax.set_title(f"Profil sensor - {sample_id} (z-score)", pad=22)
    ax.grid(alpha=0.4)
    return _save(fig, config.PLOT_DIR / f"radar_{_slug(sample_id)}.png")


def cluster_profile(bundle: models.ModelBundle) -> str:
    if not bundle.clusters:
        return ""

    labels = _labels()
    angles = np.linspace(0, 2 * np.pi, len(config.SENSORS), endpoint=False).tolist()
    closed_angles = angles + angles[:1]
    colors = ["#0f766e", "#b45309", "#4338ca", "#be123c", "#4d7c0f"]

    fig, ax = plt.subplots(figsize=(7, 7), subplot_kw={"polar": True})
    for number, (cluster, members) in enumerate(sorted(bundle.clusters.items())):
        profile = bundle.cluster_profile.get(str(cluster), {})
        if not profile:
            continue
        values = [float(profile.get(s, 0.0)) for s in config.SENSORS]
        values += values[:1]
        ax.plot(closed_angles, values, linewidth=2, color=colors[number % len(colors)],
                label=f"Klaster {cluster} (n={len(members)})")

    ax.set_xticks(closed_angles[:-1])
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylim(-3, 3)
    ax.set_title("Profil rata-rata per klaster (z-score)", pad=24)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.12), fontsize=9)
    return _save(fig, config.PLOT_DIR / "cluster_profile.png")


def pca_scatter(bundle: models.ModelBundle) -> str:
    pca = bundle.pca
    if pca is None or not bundle.clusters:
        return ""

    coordinates = pca.transform(bundle.frame.to_numpy())
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    groups: dict[Any, list[int]] = {}
    for position, sample_id in enumerate(bundle.sample_ids):
        groups.setdefault(bundle.clusters.get(sample_id, -1), []).append(position)

    for cluster, positions in sorted(groups.items()):
        points = coordinates[positions]
        ax.scatter(
            points[:, 0],
            points[:, 1],
            s=110,
            alpha=0.85,
            label=f"Klaster {cluster}",
            edgecolors="white",
            linewidths=1.2,
        )
        for offset, position in enumerate(positions):
            ax.annotate(
                bundle.sample_ids[position],
                (points[offset, 0], points[offset, 1]),
                textcoords="offset points",
                xytext=(7, 5),
                fontsize=7,
            )

    explained = pca.explained_variance_ratio_
    ax.set_xlabel(f"PC1 ({explained[0] * 100:.1f}% varians)")
    ax.set_ylabel(f"PC2 ({explained[1] * 100:.1f}% varians)")
    ax.set_title("Posisi sampel pada ruang PCA")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)
    return _save(fig, config.PLOT_DIR / "pca_scatter.png")


def fingerprint(bundle: models.ModelBundle, sample_id: str) -> str:
    """Bar chart 'aroma fingerprint' seperti yang dibuat di notebook Colab.

    Diagram batang nilai rata-rata respons 10 sensorGas untuk satu sampel teh.
    Inilah gambar yang dikirim ke Gemini sebagai input vision, jadi label sumbu
    sengaja dibuat besar dan kontras tinggi agar model multimodal bisa
    membaca nama sensornya dengan andal.
    """
    index = bundle.sample_ids.index(sample_id)
    row = bundle.frame.iloc[index]
    values = [float(row[s]) for s in config.SENSORS]

    fig, ax = plt.subplots(figsize=(10, 5))
    # Warna dibedakan menurut zona z-score agar pola tonjolan terbaca sekilas.
    colors = [
        "#dc2626" if v >= 0.8 else ("#f59e0b" if v <= -0.8 else "#0f766e")
        for v in values
    ]
    ax.bar(range(len(values)), values, color=colors, edgecolor="white", linewidth=0.8)
    ax.axhline(0, color="#334155", linewidth=1.2)

    ax.set_xticks(range(len(values)))
    ax.set_xticklabels(_labels(), fontsize=11, fontweight="bold")
    ax.set_ylabel("Rata-rata respons sensor (z-score)", fontsize=10)
    ax.set_title(
        f"Profil Respon Sensor T-Nose (Aroma Fingerprint) - {sample_id}",
        fontsize=12,
        fontweight="bold",
    )
    ax.grid(axis="y", alpha=0.3)
    ax.set_ylim(min(-0.6, min(values) * 1.15), max(0.6, max(values) * 1.2))

    legend = [
        ("z >= +0.8 (TINGGI)", "#dc2626"),
        ("-0.8 < z < +0.8 (NORMAL)", "#0f766e"),
        ("z <= -0.8 (RENDAH)", "#f59e0b"),
    ]
    from matplotlib.patches import Patch

    ax.legend(
        handles=[Patch(facecolor=color, label=label) for label, color in legend],
        fontsize=8,
        loc="upper right",
    )

    return _save(fig, config.PLOT_DIR / f"fingerprint_{_slug(sample_id)}.png")


def wheel_chart(
    bundle: models.ModelBundle,
    sample_id: str,
    rollup: list[dict[str, Any]],
) -> str:
    """Diagram batang intensitas term roda aroma untuk satu sampel.

    Meniru tata letak roda aroma: kategori di kiri, term deskriptor di kanan,
    sehingga user bisa membaca 'ringkasan aroma' tanpa perlu brochure.
    """
    if not rollup:
        return ""

    terms: list[dict[str, Any]] = []
    for bucket in rollup:
        for term_id in bucket.get("terms", []):
            terms.append({"id": term_id, "category": bucket["category"]})
    if not terms:
        return ""

    # Bucket per kategori supaya term deskriptor bisa dicantumkan di(sumbu.
    by_category: dict[str, list[str]] = {}
    for term in terms:
        by_category.setdefault(term["category"], []).append(term["id"])

    # Intensity diukur per kategori (akumulasi term di dalamnya) supaya grafik
    # konsisten dengan category_rollup, bukan dengan intensity per term.
    fig, ax = plt.subplots(figsize=(9, 0.6 * len(rollup) + 2))
    labels = [f"{b['label_id']} ({b['category']})" for b in rollup]
    values = [float(b["intensity"]) for b in rollup]
    colors = ["#0f766e", "#b45309", "#4338ca", "#be123c", "#4d7c0f", "#0369a1"][: len(rollup)]

    ax.barh(labels[::-1], values[::-1], color=colors[::-1], edgecolor="white")
    ax.set_xlabel("Intensitas aroma terindikasi (0-1)", fontsize=10)
    ax.set_title(f"Intensitas kategori aroma - {sample_id}", fontsize=12, fontweight="bold")
    ax.set_xlim(0, max(values) * 1.25 if values else 1)
    ax.grid(axis="x", alpha=0.3)
    for index, value in enumerate(values[::-1]):
        member = ", ".join(by_category.get(rollup[index]["category"], []))
        ax.text(value, index, f"  {value:.2f}  [{member}]", va="center", fontsize=8)

    return _save(fig, config.PLOT_DIR / f"wheel_{_slug(sample_id)}.png")


def importance(features: list[dict[str, Any]], title: str, filename: str) -> str:
    if not features:
        return ""

    ordered = list(reversed(features))
    names = [str(f["sensor"]) for f in ordered]
    values = [float(f.get("importance", f.get("contribution", 0.0))) for f in ordered]
    colors = ["#14b8a6" if v >= 0 else "#f87171" for v in values]

    fig, ax = plt.subplots(figsize=(7, max(3, 0.5 * len(names))))
    ax.barh(names, values, color=colors)
    ax.set_xlabel("Nilai penting")
    ax.set_title(title)
    ax.grid(axis="x", alpha=0.3)
    for index, value in enumerate(values):
        ax.text(value, index, f" {value:+.4f}", va="center", fontsize=8)
    return _save(fig, config.PLOT_DIR / filename)


def _slug(value: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in str(value))


def render_all(bundle: models.ModelBundle, importance_features: list[dict[str, Any]] | None = None) -> dict[str, str]:
    """Buat seluruh plot global. Plot per-sampel dibuat on-demand."""
    plots = {
        "pca_scatter": pca_scatter(bundle),
        "cluster_profile": cluster_profile(bundle),
    }
    if importance_features:
        plots["importance"] = importance(
            importance_features,
            "Permutation importance (DALEX)",
            "importance.png",
        )
    return {k: v for k, v in plots.items() if v}
