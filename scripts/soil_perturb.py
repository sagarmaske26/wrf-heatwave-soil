"""Create DRY20 / WET20 initial conditions from an untouched CTRL wrfinput_d01.

Rule (relative +/-20 %, all four Noah layers, land points only):
    DRY20: theta_new = max(0.8 * theta, min(theta, DRYSMC[soil]))
    WET20: theta_new = min(1.2 * theta, max(theta, MAXSMC[soil]))
The clamp keeps every value inside Noah's physical range for its soil type
(DRYSMC = WLTSMC in the STAS table; MAXSMC = porosity) and never moves a cell in
the opposite direction, even where the driving analysis is already out of range.

Excluded points: LANDMASK == 0, urban (LU_INDEX == ISURBAN), soil categories
water (14) and land ice (16), and any point whose soil class has MAXSMC <= 0.

SH2O is set equal to the new SMOIS. On a cold start Noah's LSMINIT rebuilds SH2O
from SMOIS anyway (phys/module_sf_noahdrv.F lines 1919-1966); setting it here keeps
the file self-consistent. Nothing else in the file is changed, and the audit
step proves it by comparing every other variable with the CTRL input.

Usage:
    python scripts/soil_perturb.py --ctrl <CTRL wrfinput_d01> --experiment DRY20 \
        --soilparm <WRF>/run/SOILPARM.TBL --out <new path>
"""
import argparse
import json
import pathlib
import shutil
import sys

import netCDF4
import numpy as np

FACTORS = {"DRY20": 0.8, "WET20": 1.2}
EXCLUDED_SOIL = (14, 16)  # WATER, OTHER(land-ice) in STAS
CHANGED = ("SMOIS", "SH2O")


def read_stas(path):
    """Return {soil_class: (DRYSMC, MAXSMC)} from the STAS block of SOILPARM.TBL."""
    lines = path.read_text().splitlines()
    start = lines.index("STAS") + 2  # skip the name line and the "19,1 'BB DRYSMC ...'" header
    table = {}
    for line in lines[start:]:
        if not line[:1].isdigit():
            break
        cols = [c.strip() for c in line.split(",")]
        table[int(cols[0])] = (float(cols[2]), float(cols[4]))
    return table


def perturb(smois, landmask, isltyp, lu_index, isurban, experiment, stas):
    """Return the perturbed SMOIS array and a summary dict. Arrays are (layers, y, x)."""
    f = FACTORS[experiment]
    dry = np.zeros(isltyp.shape)
    smax = np.zeros(isltyp.shape)
    for k, (d, m) in stas.items():
        dry[isltyp == k] = d
        smax[isltyp == k] = m
    active = (landmask == 1) & (lu_index != isurban) & ~np.isin(isltyp, EXCLUDED_SOIL) & (smax > 0)
    scaled = smois * f
    if f < 1:
        new = np.maximum(scaled, np.minimum(smois, dry))
    else:
        new = np.minimum(scaled, np.maximum(smois, smax))
    out = np.where(active[None], new, smois).astype(smois.dtype)
    hit = active[None] & ~np.isclose(out, scaled)
    summary = {
        "experiment": experiment,
        "factor": f,
        "active_points": int(active.sum()),
        "clamped_layer_values": int(hit.sum()),
    }
    return out, summary


def audit(ctrl, new):
    """Fail unless only SMOIS/SH2O differ between the two files."""
    with netCDF4.Dataset(ctrl) as a, netCDF4.Dataset(new) as b:
        if set(a.variables) != set(b.variables):
            raise SystemExit("variable sets differ")
        for name in a.variables:
            if name in CHANGED:
                continue
            x, y = a[name][:], b[name][:]
            if not np.array_equal(np.ma.getdata(x), np.ma.getdata(y)):
                raise SystemExit(f"unexpected change in {name}")
        for name in a.ncattrs():
            if name != "TITLE" and str(a.getncattr(name)) != str(b.getncattr(name)):
                raise SystemExit(f"unexpected change in global attribute {name}")


def main(argv=None):
    p = argparse.ArgumentParser(description="DRY20/WET20 soil moisture perturbation")
    p.add_argument("--ctrl", required=True)
    p.add_argument("--experiment", required=True, choices=sorted(FACTORS))
    p.add_argument("--out", required=True)
    p.add_argument("--soilparm", required=True, help="SOILPARM.TBL from the WRF run folder")
    a = p.parse_args(argv)
    out = pathlib.Path(a.out)
    if out.exists():
        sys.exit(f"refusing to overwrite {out}")
    stas = read_stas(pathlib.Path(a.soilparm))
    shutil.copy2(a.ctrl, out)
    out.chmod(0o644)  # CTRL inputs are kept read-only; the copy must be writable
    with netCDF4.Dataset(out, "r+") as nc:
        isurban = int(nc.getncattr("ISURBAN"))
        smois = nc["SMOIS"][0]
        new, summary = perturb(
            np.ma.getdata(smois), nc["LANDMASK"][0], nc["ISLTYP"][0], nc["LU_INDEX"][0],
            isurban, a.experiment, stas)
        dzs = np.ma.getdata(nc["DZS"][0])
        dw = ((new - np.ma.getdata(smois)) * dzs[:, None, None]).sum(axis=0) * 1000.0
        active = dw != 0
        summary["column_water_change_mm_mean_over_changed"] = float(dw[active].mean()) if active.any() else 0.0
        nc["SMOIS"][0] = new
        nc["SH2O"][0] = new
        nc.setncattr("SOIL_PERTURBATION", json.dumps(summary))
    audit(a.ctrl, out)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
