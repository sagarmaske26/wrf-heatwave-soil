"""Integrity checks and CTRL/DRY20/WET20 comparison for the 10-day runs.

Usage: python scripts/compare_experiments.py <runs dir> <met_em dir> <figure dir>
Reads <runs dir>/{CTRL,DRY20,WET20}/wrfout_d01_* (hourly).
"""
import sys, glob, numpy as np, netCDF4, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt, cartopy.crs as ccrs, cartopy.feature as cf

runs, metdir, figdir = sys.argv[1:4]
EXPS = ("CTRL", "DRY20", "WET20")
COL = {"CTRL": "k", "DRY20": "tab:red", "WET20": "tab:blue"}
VARS = ("T2", "HFX", "LH", "PBLH", "Q2")
BOX = dict(lat=(36, 52), lon=(-10, 10))  # western Europe: Iberia, France, Benelux


def load(exp):
    files = sorted(glob.glob(f"{runs}/{exp}/wrfout_d01_*"))
    out = {v: [] for v in VARS + ("SMOIS1", "RAIN", "Times")}
    bad = set()
    for f in files:
        with netCDF4.Dataset(f) as nc:
            for v in nc.variables:  # every float field in every frame must be finite
                if nc[v].dtype.kind == "f" and not np.isfinite(np.asarray(nc[v][:])).all():
                    bad.add(v)
            for v in VARS:
                out[v].append(np.asarray(nc[v][:]))
            out["SMOIS1"].append(np.asarray(nc["SMOIS"][:, 0]))
            out["RAIN"].append(np.asarray(nc["RAINC"][:]) + np.asarray(nc["RAINNC"][:]))
            out["Times"] += ["".join(t.astype(str)) for t in nc["Times"][:]]
            if f == files[0]:
                out["static"] = {k: np.asarray(nc[k][0]) for k in ("XLAT", "XLONG", "LANDMASK", "LU_INDEX")}
                out["attrs"] = {k: getattr(nc, k) for k in ("STAND_LON", "CEN_LAT", "TRUELAT1", "TRUELAT2", "ISURBAN")}
    for v in VARS + ("SMOIS1", "RAIN"):
        out[v] = np.concatenate(out[v])
    return out, bad, len(files)


D = {}
for e in EXPS:
    D[e], bad, nf = load(e)
    t = D[e]["Times"]
    hourly = all(np.datetime64(t[i + 1].replace("_", "T")) - np.datetime64(t[i].replace("_", "T")) == np.timedelta64(1, "h")
                 for i in range(len(t) - 1))
    print(f"{e}: {nf} files, {len(t)} frames {t[0]} -> {t[-1]}, continuous hourly: {hourly}, non-finite fields: {sorted(bad) or 'none'}")

s = D["CTRL"]["static"]; a = D["CTRL"]["attrs"]
lat, lon = s["XLAT"], s["XLONG"]
land = (s["LANDMASK"] == 1) & (s["LU_INDEX"] != a["ISURBAN"])
box = land & (lat >= BOX["lat"][0]) & (lat <= BOX["lat"][1]) & (lon >= BOX["lon"][0]) & (lon <= BOX["lon"][1])
times = np.array([np.datetime64(x.replace("_", "T")) for x in D["CTRL"]["Times"]])
days = np.arange(np.datetime64("2022-07-13"), np.datetime64("2022-07-22"))  # full UTC days after day 1


def daily_max_t2(e):
    t2 = D[e]["T2"] - 273.15
    return np.stack([t2[(times >= d) & (times < d + 1)].max(0) for d in days])


TX = {e: daily_max_t2(e) for e in EXPS}

# ---- CTRL vs its driving analysis (FNL 2 m temperature on the WRF grid, from met_em) ----
print("\nCTRL T2 vs FNL analysis 2 m T (met_em surface level), land, every 6 h:")
bias, rmse, lab = [], [], []
for i, tt in enumerate(times):
    if tt.astype(object).hour % 6:
        continue
    f = f"{metdir}/met_em.d01.{str(tt).replace('T', '_')}.nc"
    with netCDF4.Dataset(f) as nc:
        obs = np.asarray(nc["TT"][0, 0]) - 273.15
    dif = D["CTRL"]["T2"][i] - 273.15 - obs
    bias.append(dif[land].mean()); rmse.append(np.sqrt((dif[land] ** 2).mean())); lab.append(tt)
print(f"  mean bias {np.mean(bias):+.2f} C, mean RMSE {np.mean(rmse):.2f} C over {len(lab)} times "
      f"(00 UTC bias {np.mean(bias[0::4]):+.2f}, 12 UTC bias {np.mean(bias[2::4]):+.2f})")

# ---- Sensitivity summary ----
print("\nInitial top-layer soil moisture (m3/m3), land mean | W. Europe box:")
for e in EXPS:
    print(f"  {e}: {D[e]['SMOIS1'][0][land].mean():.3f} | {D[e]['SMOIS1'][0][box].mean():.3f}")
print("\nMean daily max T2, 13-21 Jul (C): land | W. Europe box; difference vs CTRL")
for e in EXPS:
    m = TX[e].mean(0)
    d = m - TX["CTRL"].mean(0)
    print(f"  {e}: {m[land].mean():.2f} | {m[box].mean():.2f}   diff {d[land].mean():+.2f} | {d[box].mean():+.2f}  "
          f"(box 5-95%: {np.percentile(d[box], 5):+.2f} to {np.percentile(d[box], 95):+.2f})")
print("\nDaily W. Europe box Tmax difference vs CTRL (C), by day:")
print("  day        " + "  ".join(str(d)[5:] for d in days))
for e in ("DRY20", "WET20"):
    print(f"  {e:9s}  " + "  ".join(f"{(TX[e][k] - TX['CTRL'][k])[box].mean():+5.2f}" for k in range(len(days))))
mid = np.array([tt.astype(object).hour == 12 for tt in times]) & (times >= days[0])
print("\n12 UTC W. Europe box means, 13-21 Jul: LH, HFX (W/m2), evaporative fraction, PBLH (m); 10-day rain (mm)")
for e in EXPS:
    lh, hf = D[e]["LH"][mid].mean(0), D[e]["HFX"][mid].mean(0)
    ef = lh / np.maximum(lh + hf, 1)
    print(f"  {e}: LH {lh[box].mean():.0f}  HFX {hf[box].mean():.0f}  EF {ef[box].mean():.2f}  "
          f"PBLH {D[e]['PBLH'][mid].mean(0)[box].mean():.0f}  rain {D[e]['RAIN'][-1][box].mean():.1f}")

# ---- Figure 1: time series over the W. Europe box ----
fig, ax = plt.subplots(4, 1, figsize=(11, 12), sharex=True)
for e in EXPS:
    ax[0].plot(times, (D[e]["T2"] - 273.15)[:, box].mean(1), COL[e], label=e)
    ax[1].plot(times, D[e]["SMOIS1"][:, box].mean(1), COL[e])
    ax[2].plot(times, D[e]["LH"][:, box].mean(1), COL[e])
    ax[3].plot(times, D[e]["HFX"][:, box].mean(1), COL[e])
for x, t in zip(ax, ("2 m temperature (°C)", "Top-layer soil moisture (m³ m⁻³)", "Latent heat flux (W m⁻²)", "Sensible heat flux (W m⁻²)")):
    x.set_ylabel(t); x.grid(alpha=0.3)
ax[0].legend(); ax[0].set_title("Western Europe land mean (36–52°N, 10°W–10°E), hourly, 12–22 July 2022")
fig.savefig(f"{figdir}/sensitivity_timeseries.png", dpi=100, bbox_inches="tight")

# ---- Figure 2: maps of mean daily Tmax and 12 UTC LH, with differences ----
proj = ccrs.LambertConformal(central_longitude=a["STAND_LON"], central_latitude=a["CEN_LAT"],
                             standard_parallels=(a["TRUELAT1"], a["TRUELAT2"]))
LH12 = {e: D[e]["LH"][mid].mean(0) for e in EXPS}
fig, ax = plt.subplots(2, 3, figsize=(18, 10), subplot_kw={"projection": proj})
panels = [(TX["CTRL"].mean(0), "CTRL mean daily max T2 (°C)", "RdYlBu_r", None),
          (TX["DRY20"].mean(0) - TX["CTRL"].mean(0), "DRY20 − CTRL daily max T2 (°C)", "RdBu_r", 3),
          (TX["WET20"].mean(0) - TX["CTRL"].mean(0), "WET20 − CTRL daily max T2 (°C)", "RdBu_r", 3),
          (LH12["CTRL"], "CTRL 12 UTC latent heat flux (W m⁻²)", "Blues", None),
          (LH12["DRY20"] - LH12["CTRL"], "DRY20 − CTRL 12 UTC latent heat (W m⁻²)", "BrBG", 150),
          (LH12["WET20"] - LH12["CTRL"], "WET20 − CTRL 12 UTC latent heat (W m⁻²)", "BrBG", 150)]
for x, (data, title, cm, lim) in zip(ax.flat, panels):
    kw = dict(vmin=-lim, vmax=lim) if lim else {}
    m = x.pcolormesh(lon, lat, data, transform=ccrs.PlateCarree(), cmap=cm, shading="auto", **kw)
    x.coastlines("50m", lw=0.5); x.add_feature(cf.BORDERS, lw=0.3); x.set_title(title); fig.colorbar(m, ax=x, shrink=0.7)
fig.suptitle("10-day runs, means over 13–21 July 2022 (day 1 excluded)")
fig.savefig(f"{figdir}/sensitivity_maps.png", dpi=90, bbox_inches="tight")

# ---- Figure 3: CTRL vs FNL ----
fig, x = plt.subplots(figsize=(10, 3.5))
x.plot(lab, bias, "o-", label="bias (WRF − FNL)"); x.plot(lab, rmse, "s-", label="RMSE")
x.axhline(0, color="grey", lw=0.5); x.set_ylabel("°C"); x.legend(); x.grid(alpha=0.3)
x.set_title("CTRL 2 m temperature vs FNL analysis, all land points, every 6 h")
fig.savefig(f"{figdir}/ctrl_vs_fnl_t2.png", dpi=100, bbox_inches="tight")
print("\nfigures:", figdir)
