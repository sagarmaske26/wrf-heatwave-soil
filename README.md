# Effect of Soil Moisture on the July 2022 European Heatwave: A WRF Sensitivity Study

**Question:** how much hotter or cooler does a heatwave get if the soil starts drier or wetter?

**Answer:** with 20 % less soil water, the average daily maximum temperature in Western Europe rises by **0.70 °C**. With 20 % more, it falls by **0.72 °C**. Drier soil evaporates less, so more of the sun's energy heats the air.

![Temperature and evaporation in the three runs](figures/sensitivity_maps.png)

## Experiments

Three 10-day WRF simulations, identical except for the soil moisture at the start.

| Run | Starting soil moisture |
|---|---|
| CTRL | from the analysis |
| DRY20 | 20 % less |
| WET20 | 20 % more |

The change applies to non-urban land in all four soil layers, and stays within the physical limits of each soil type.

## Model setup

| | |
|---|---|
| Model | WRF 4.6.1, WPS 4.5 |
| Period | 12 to 22 July 2022, 00 UTC |
| Domain | Europe, 15 km, 300 × 250 grid points (staggered), 44 layers up to 50 hPa |
| Start and boundary data | NCEP GDAS/FNL analysis, 0.25°, every 6 hours |
| Physics | WSM6 microphysics, RRTMG radiation, YSU boundary layer, Kain–Fritsch convection, Noah land surface |
| Computing | 32 cores per run, Slurm and MPI |

## Results

Western Europe (36–52°N, 10°W–10°E), non-urban land, 13 to 21 July. Rain is the total over all 10 days.

| | CTRL | DRY20 | WET20 |
|---|---|---|---|
| Mean daily maximum 2 m temperature (°C) | 32.78 | 33.48 | 32.06 |
| Evaporative fraction, 12 UTC | 0.23 | 0.17 | 0.30 |
| Boundary layer height, 12 UTC (m) | 1744 | 1857 | 1639 |
| Rain (mm) | 2.3 | 1.3 | 3.6 |

The effect is strongest in France, Central Europe and the Balkans. It is weak in Iberia and the Sahara, where the soil was already close to its dry limit.

![Hourly means over Western Europe](figures/sensitivity_timeseries.png)

**Check against the analysis:** CTRL is 0.70 °C warmer than FNL over land on average, with an RMSE of 2.16 °C. Full numbers are in [`results/summary.txt`](results/summary.txt).

## Limitations

- One simulation per experiment, so there is no measure of random variability.
- Checked only against the analysis that also drives the model, not against independent observations.
- The analysis temperature is not corrected for differences in terrain height.

## Repeat it

You need WRF 4.6.1 and WPS 4.5 (compiled), the WPS geography data, and Python with the packages in `requirements.txt`.

1. Download the weather data: `bash scripts/get_fnl.sh <folder>`
2. Run `geogrid`, `ungrib` (with `Vtable.GFS`) and `metgrid` with `config/namelist.wps`, then `real.exe` with `config/namelist.input`.
3. Make the two changed soil files:
   `python scripts/soil_perturb.py --ctrl <wrfinput_d01> --experiment DRY20 --soilparm <WRF>/run/SOILPARM.TBL --out <soil folder>/wrfinput_DRY20` (the same for `WET20`)
4. Put your paths in `config/paths.sh`, then run `sbatch --job-name=CTRL slurm/run_wrf.sh`, and the same with `DRY20` and `WET20`.
5. Compare: `python scripts/compare_experiments.py <runs folder> <met_em folder> figures`

Test the soil script with `python scripts/test_soil_perturb.py <WRF>/run/SOILPARM.TBL`.

## Notes

The model output is too large to include. Weather data: NCEP GDAS/FNL 0.25°, NSF NCAR dataset d083003. Model: [WRF](https://github.com/wrf-model/WRF).

The scripts were written with the help of an AI assistant (Claude).
