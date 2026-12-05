"""Converts forecast_pipeline.py (cells separated by '# %%') into a Jupyter notebook (no extra libraries needed)."""
import json, re
src = open("forecast_pipeline.py").read()
cells, cur, kind = [], [], "code"
def flush():
    global cur
    body = "\n".join(cur).strip("\n")
    if body:
        if kind == "markdown":
            body = "\n".join(re.sub(r"^# ?", "", l) for l in body.split("\n"))
            cells.append({"cell_type": "markdown", "metadata": {}, "source": body.splitlines(True)})
        else:
            cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": body.splitlines(True)})
    cur = []
for line in src.split("\n"):
    if line.startswith("# %%"):
        flush(); kind = "markdown" if "[markdown]" in line else "code"
    else:
        cur.append(line)
flush()
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("hospital_demand_forecasting.ipynb", "w"), indent=1)
print("notebook cells:", len(cells))
