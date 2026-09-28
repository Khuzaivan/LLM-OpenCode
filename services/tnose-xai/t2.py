import json, dataset, models, explainers, plots
b = models.load()
out = explainers.explain_all(b, dataset.load_dataset()["samples"][5])
gi = out["methods"].get("global_importance", {}).get("features")
print(plots.render_all(b, gi))
print(plots.radar(b, b.sample_ids[5]))
print(plots.importance(out["methods"]["breakdown"]["features"], "Break Down", "breakdown_tmp.png"))
