import json
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

OUT = Path("reports/figures/testing")
OUT.mkdir(parents=True, exist_ok=True)

data = json.loads(
    Path("reports/testing/api_test_results.json")
    .read_text()
)

df = pd.DataFrame(data["results"])

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False
})

# 1. Test success rate

fig, ax = plt.subplots(figsize=(8, 6))

ax.pie(
    [data["passed"], data["failed"]],
    colors=["#347864", "#D65A5A"],
    startangle=90,
    wedgeprops={"width": 0.25}
)

ax.text(
    0, 0.08,
    f'{data["success_rate_percent"]:.0f}%',
    ha="center",
    va="center",
    fontsize=38,
    fontweight="bold"
)

ax.text(
    0, -0.2,
    f'{data["passed"]}/{data["total_tests"]} tests passed',
    ha="center"
)

ax.set_title(
    "REST API Integration Testing",
    fontsize=18,
    pad=20
)

fig.tight_layout()

fig.savefig(
    OUT / "01_api_test_success_rate.png",
    dpi=200,
    bbox_inches="tight"
)

plt.close(fig)

# 2. Response time by test

timing = df.dropna(
    subset=["response_ms"]
).sort_values("response_ms")

fig, ax = plt.subplots(figsize=(12, 8))

ax.barh(
    timing["test"],
    timing["response_ms"],
    color="#347864"
)

ax.set_xlabel("Response time (milliseconds)")
ax.set_title("REST API Response Time by Test")
ax.grid(axis="x", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUT / "02_api_response_times.png",
    dpi=200,
    bbox_inches="tight"
)

plt.close(fig)

# 3. HTTP response codes

counts = df["http_code"].value_counts().sort_index()

fig, ax = plt.subplots(figsize=(8, 5))

bars = ax.bar(
    counts.index.astype(int).astype(str),
    counts.values,
    color="#347864"
)

ax.bar_label(bars)
ax.set_xlabel("HTTP status code")
ax.set_ylabel("Number of tests")
ax.set_title("HTTP Response Code Distribution")

fig.tight_layout()

fig.savefig(
    OUT / "03_http_response_codes.png",
    dpi=200,
    bbox_inches="tight"
)

plt.close(fig)

df.to_csv(
    "reports/testing/api_test_results.csv",
    index=False
)

print("TEST VISUALIZATIONS COMPLETED")
print("Mean response time:", timing.response_ms.mean())
print("Median response time:", timing.response_ms.median())
print("Maximum response time:", timing.response_ms.max())

