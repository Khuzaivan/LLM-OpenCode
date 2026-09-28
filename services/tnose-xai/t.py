import json
import dataset, models, explainers
b = models.load()
s = b.sample_ids[5]
row = dataset.load_dataset()["samples"][5]
print("sample:", s, "cluster:", b.clusters.get(s))
out = explainers.explain_all(b, row)
for k, v in out["methods"].items():
    print("\n==", k, "==")
    print("  ", v.get("method"))
    for f in v.get("features", [])[:5]:
        print("   ", f)
print("\nerrors:", out["errors"])
