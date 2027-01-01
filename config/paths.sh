# Edit these paths for your own system.
WRF_DIR=/path/to/WRF                 # compiled WRF 4.6.1 (em_real), holds main/wrf.exe and run/
REAL_DIR=/path/to/real_output        # wrfinput_d01, wrfbdy_d01 and wrflowinp_d01 made by real.exe
SOIL_DIR=/path/to/soil_files         # wrfinput_DRY20 and wrfinput_WET20 made by soil_perturb.py
RUNS_DIR=/path/to/runs               # results go to RUNS_DIR/CTRL, RUNS_DIR/DRY20, RUNS_DIR/WET20
# Load the MPI and NetCDF libraries WRF was compiled with here, for example:
# module load openmpi netcdf-c netcdf-fortran
