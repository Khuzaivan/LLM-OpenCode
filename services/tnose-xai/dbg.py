import warnings; warnings.filterwarnings("ignore")
import dataset, models, explainers, dalex as dx
b = models.load()
row = dataset.load_dataset()["samples"][5]
exp = explainers._explainer(b)
obs = explainers._observation_frame(b, row)
print("obs type", type(obs)); print(obs)
bd = exp.predict_parts(obs, type="break_down")
print("\n-- bd.result type", type(bd.result)); print(bd.result)
print("\n-- bd.result.iloc[0]"); print(bd.result.iloc[0]); print(type(bd.result.iloc[0]))
sh = exp.predict_parts(obs, type="shap", B=5, random_state=42)
print("\n-- shap.result"); print(sh.result)
vi = exp.model_parts()
print("\n-- vi.result"); print(vi.result); print("cols:", list(vi.result.columns))
