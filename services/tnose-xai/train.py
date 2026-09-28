"""Entry point latihan: latih model black-box lalu simpan artefak.

    conda run -n tnose python train.py
    conda run -n tnose python train.py --clusters 4
"""

from __future__ import annotations

import argparse
import json
import sys

import config
import models


def main() -> int:
    parser = argparse.ArgumentParser(description="Latih black-box model T-Nose")
    parser.add_argument("--clusters", type=int, default=3, help="jumlah KMeans saat mode unsupervised")
    args = parser.parse_args()

    bundle = models.train(n_clusters=args.clusters)
    models.save(bundle)

    print(json.dumps(bundle.metrics, indent=2, ensure_ascii=False))
    target_path = config.CLASSIFIER_PATH if bundle.target_kind == "classification" else config.REGRESSOR_PATH
    print(f"\nModel disimpan: {target_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
