---
title: "Colombia's grid lost 10% of its midday inertia as solar doubled. I measured it with Python"
published: false
description: "Midday inertia in Colombia's power grid fell 10.5% between 2024 and 2026 as the solar share doubled. Here is how I estimated it from public XM data, and why it matters for grid stability."
tags: python, datascience, energy, opensource
cover_image: https://raw.githubusercontent.com/ferserna95/power-system-stability/main/docs/devto/cover.png
---

Every few weeks a new solar park is announced in Colombia, and the conversation around them is almost always about megawatts, prices and emissions. What rarely comes up, at least with any technical rigor, is what photovoltaic plants *don't* bring to the grid: **inertia**. They connect through inverters, they have no rotating mass, and by default they contribute zero inertia. That detail tends to get lost in the hype.

I'm an electrical engineer who now works in data engineering, so I wanted to move that discussion from opinions to numbers. Colombia's system operator, XM, publishes hourly generation for every plant, but not an estimate of grid inertia. So I built one from the public data, in Python, and open-sourced everything.

Spoiler: the results are what an engineer would expect. Colombia has a robust generation mix, built on hydropower with thermal plants as backup, and that is exactly what the data shows. The point isn't the surprise; it's having a number instead of a hunch.

**TL;DR**

- Midday inertia fell from **4.25 s to 3.80 s (−10.5%)** between 2024 and 2026, while the midday solar share doubled.
- The hour with the least inertia moved from **03:00 to 09:00**, right when solar ramps up.
- Hydrology matters as much as solar: in dry years Colombia burns more gas and coal, and those thermal plants add inertia back.
- In a classic stability model, 10.5% less inertia means about **5% less time to clear a short circuit** before generators lose synchronism.

## Why should a data person care about inertia?

Every hydro or thermal generator is a huge rotating machine spinning in sync with the grid at 60 Hz. That rotating mass stores kinetic energy. When a big power plant suddenly trips, the grid frequency starts to fall, and for the first few seconds the only thing slowing that fall is the energy stored in all those spinning rotors. Then the governors kick in.

Solar panels connect through power electronics (inverters). They don't spin, so by default they add **zero** inertia. Replace enough spinning machines with inverters and frequency moves faster after every disturbance, and protection systems have less time to act.

Two formulas are enough to follow the rest of this post. The kinetic energy stored in the grid is the sum over every synchronous machine that is online:

```
E_k = Σ H_i · S_i        (H: inertia constant in seconds, S: machine rating in MVA)
```

And right after losing ΔP megawatts of generation, the initial rate of change of frequency (RoCoF) is:

```
RoCoF = ΔP · f0 / (2 · E_k)        (f0 = 60 Hz in Colombia)
```

Less `E_k`, faster frequency drop.

## The data: 25,560 hours from XM's public API

XM publishes plant-level data through a public REST API ([API_XM](https://github.com/EquipoAnaliticaXM/API_XM)). I pulled four things for every hour from January 2024 to November 2026:

- generation of every plant (`Gene`)
- daily net effective capacity of every plant (`CapEfecNeta`)
- system demand (`DemaReal`)
- the list of resources with their technology (hydro, thermal, cogeneration, solar, wind)

The API is plain JSON over POST, limited to roughly a month per request, so the script splits the period into chunks and fetches them in parallel:

```python
def post(endpoint: str, body: dict) -> list[dict]:
    req = urllib.request.Request(
        f"https://servapibi.xm.com.co/{endpoint}",
        data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r).get("Items") or []

gen = post("hourly", {"MetricId": "Gene", "Entity": "Recurso",
                      "StartDate": "2024-01-01", "EndDate": "2024-01-30"})
```

Plant-level rows are aggregated on the fly into one row per hour with generation and online capacity per technology. The final CSV is small enough to version in the repo.

## The hard part: we don't know which units are spinning

A plant like a big hydro station has several units. XM tells you the plant produced 600 MW, but not whether that was four units at full load or six at partial load, and that changes the inertia. Instead of guessing, I computed a **band**:

- **Lower bound:** only the capacity needed for the hour's output is spinning.
- **Upper bound:** the whole capacity of every plant that generated is spinning.

```python
H = {"hydro": 3.0, "thermal": 4.0, "cogeneration": 2.5}   # seconds
PF = 0.9                                                  # power factor

def kinetic_energy(df):
    low  = sum(H[t] * df[f"p_{t}"]   for t in H) / PF / 1000   # GW·s
    high = sum(H[t] * df[f"cap_{t}"] for t in H) / PF / 1000
    return pd.DataFrame({"ek_low": low, "ek_high": high,
                         "ek_mid": (low + high) / 2})
```

The inertia constants are typical mid-range values from Kundur's *Power System Stability and Control* (1994). Solar and wind contribute nothing. To compare hours with different demand, I also express inertia as a system constant on a demand base, `H_sys = E_k / demand`, in seconds.

## Result 1: the low point moved from 3 a.m. to 9 a.m.

![Average stored kinetic energy by hour of day](https://raw.githubusercontent.com/ferserna95/power-system-stability/main/docs/devto/fig_daily_profile.png)

In 2024 and 2025 the grid had the least inertia in the early morning, when demand is lowest. That's the classic pattern. In 2026 the minimum moved to **09:00**: as solar ramps up in the morning, it pushes synchronous units offline, and the midday plateau of 2024 became a valley.

## Result 2: more solar, less inertia, but hydrology fights back

![Midday inertia by solar share](https://raw.githubusercontent.com/ferserna95/power-system-stability/main/docs/devto/fig_inertia_vs_solar.png)

Grouping the 3,195 midday hours by how much of the generation came from solar, the median inertia drops from 4.29 s when solar is 5–10% to 3.77 s when it is 20–25%. But the spread is wide, and the monthly view shows why:

![Monthly solar share, thermal share and midday inertia](https://raw.githubusercontent.com/ferserna95/power-system-stability/main/docs/devto/fig_monthly_midday.png)

Midday inertia follows the **thermal** share closely. Colombia's grid is mostly hydro, and in dry periods (El Niño in early 2024, for example) gas and coal plants run much more. They have higher inertia constants than hydro units, so inertia goes up. Solar adds a steady downward pressure underneath.

A regression with both effects makes it concrete. Holding the thermal share fixed, every **10 extra percentage points of solar lower midday inertia by 0.26 s** (95% CI 0.25–0.28 s, day-block bootstrap). Solar share alone explains 31% of the variation; adding the thermal share takes it to 74%.

## Is the result just an artifact of my assumptions?

This was my biggest worry. The constants `H = 3 s` for hydro and `4 s` for thermal are generic textbook values, not plant data.

The good news: everything is linear in `H`. If every constant is 30% higher or 30% lower, the absolute numbers move, but the **relative decline stays exactly −10.5%**. The trend is robust; the absolute level is what carries the uncertainty.

## Result 3: what this means for stability

Inertia also decides how long protection has to clear a short circuit before generators fall out of step: the *critical clearing time* (CCT). I wrote a small transient stability simulator, validated against the textbook WSCC 9-bus system, and in the classical model the relation is exact: **CCT scales with the square root of inertia**.

![CCT vs inertia](https://raw.githubusercontent.com/ferserna95/power-system-stability/main/docs/devto/fig_cct_inertia.png)

So Colombia's −10.5% means about **5% less time to clear a fault**: 161 ms becomes 152 ms in the benchmark. It's a test system, not Colombia's network, but it gives the order of magnitude. The derivation and validation are in the paper.

## Should we panic?

No. The worst-case initial RoCoF for a 300 MW trip went from 0.43 to 0.49 Hz/s, still below the 1 Hz/s limit that Ireland adopted in 2023 to run with a lot of wind. Grids with far more renewables than Colombia operate reliably, using fast frequency response, batteries, synchronous condensers and grid-forming inverters.

But you can only plan for what you measure. A grid that is losing inertia at the hours when solar peaks, at a rate hidden by hydrology, is exactly the kind of trend that should be tracked.

## Limitations

- **Unit commitment isn't public**, so absolute inertia comes as a band (about ±22%).
- **Generic inertia constants**: no plant-level data, no motor-load inertia, no synthetic inertia from converters.
- **Single-bus frequency model**: the Caribbean coast (thermal-heavy) and the interior (hydro-heavy) likely differ.
- **Classical stability model**, no exciters or governors; the CCT translation is illustrative.

## Try it yourself

Everything is open source, with tests that check the simulator against the textbook:

```bash
git clone https://github.com/ferserna95/power-system-stability.git
cd power-system-stability
pip install -e ".[dev]"
pytest                                  # validation against Anderson & Fouad
python scripts/colombia_inertia.py      # Colombia inertia figures and tables
```

- 💻 **Code and data:** [github.com/ferserna95/power-system-stability](https://github.com/ferserna95/power-system-stability)
- 📄 **Full paper (preprint, with all methods and references):** [doi.org/10.5281/zenodo.25108714](https://doi.org/10.5281/zenodo.25108714)

There are open issues if you want to contribute, from regional inertia (Caribbean vs. interior) to a frequency-nadir model with governor response, plus a good first issue for a quickstart notebook.

I'd love feedback, especially from people working on grids with high solar penetration. How does your system track inertia?

---

*AI disclosure: I used an AI assistant to help draft this post and the underlying paper. The analysis, code and data are in the open repo, and every number in it can be reproduced from there.*
