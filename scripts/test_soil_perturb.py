"""Synthetic tests for soil_perturb.py. No real model file is touched.

Run:  python scripts/test_soil_perturb.py <WRF>/run/SOILPARM.TBL
"""
import pathlib
import sys
import tempfile

import netCDF4
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import soil_perturb as sp  # noqa: E402

SOILPARM = pathlib.Path(sys.argv[1])
STAS = sp.read_stas(SOILPARM)
assert STAS[1] == (0.010, 0.339) and STAS[12] == (0.138, 0.468), STAS[1]

# Points along x: 0 loam normal, 1 water, 2 urban, 3 clay near porosity,
# 4 sand below DRYSMC (driver out of range), 5 loam above porosity.
landmask = np.array([[1, 0, 1, 1, 1, 1]])
isltyp = np.array([[6, 14, 6, 12, 1, 6]])
lu = np.array([[12, 17, 13, 12, 12, 12]])
theta = np.array([0.30, 1.00, 0.30, 0.45, 0.005, 0.50])
smois = np.repeat(theta[None, None, :], 4, axis=0)

dry, s_dry = sp.perturb(smois, landmask, isltyp, lu, 13, "DRY20", STAS)
wet, s_wet = sp.perturb(smois, landmask, isltyp, lu, 13, "WET20", STAS)
d, w = dry[0, 0], wet[0, 0]
assert np.isclose(d[0], 0.24) and np.isclose(w[0], 0.36)        # plain +/-20 %
assert d[1] == w[1] == 1.00                                       # water untouched
assert d[2] == w[2] == 0.30                                       # urban untouched
assert np.isclose(w[3], 0.468) and np.isclose(d[3], 0.36)         # WET capped at clay porosity
assert np.isclose(d[4], 0.005) and np.isclose(w[4], 0.006)        # DRY never wetter, never below input
assert np.isclose(d[5], 0.40) and np.isclose(w[5], 0.50)          # WET never drier than input
assert s_dry["active_points"] == 4 and s_wet["clamped_layer_values"] == 8, (s_dry, s_wet)
assert (dry <= smois).all() and (wet >= smois).all()

# End-to-end on a tiny synthetic file: only SMOIS and SH2O may change.
with tempfile.TemporaryDirectory() as tmp:
    ctrl = pathlib.Path(tmp) / "wrfinput_d01"
    with netCDF4.Dataset(ctrl, "w") as nc:
        nc.setncattr("ISURBAN", 13)
        nc.setncattr("TITLE", "synthetic")
        for name, n in (("Time", 1), ("soil_layers_stag", 4), ("south_north", 1), ("west_east", 6)):
            nc.createDimension(name, n)
        for name, data in (("SMOIS", smois), ("SH2O", smois)):
            nc.createVariable(name, "f4", ("Time", "soil_layers_stag", "south_north", "west_east"))[0] = data
        for name, data, typ in (("LANDMASK", landmask, "f4"), ("ISLTYP", isltyp, "i4"),
                                ("LU_INDEX", lu, "f4"), ("T2", np.full((1, 6), 300.0), "f4")):
            nc.createVariable(name, typ, ("Time", "south_north", "west_east"))[0] = data
        nc.createVariable("DZS", "f4", ("Time", "soil_layers_stag"))[0] = [0.1, 0.3, 0.6, 1.0]
    out = pathlib.Path(tmp) / "wrfinput_d01_DRY20"
    sp.main(["--ctrl", str(ctrl), "--experiment", "DRY20", "--soilparm", str(SOILPARM), "--out", str(out)])
    with netCDF4.Dataset(out) as nc:
        assert np.allclose(nc["SMOIS"][0, :, 0, 0], 0.24)
        assert np.allclose(nc["SH2O"][0], nc["SMOIS"][0])
    try:
        sp.main(["--ctrl", str(ctrl), "--experiment", "DRY20", "--soilparm", str(SOILPARM), "--out", str(out)])
        raise AssertionError("overwrite was not refused")
    except SystemExit:
        pass

print("PASS soil_perturb: 12 checks")
