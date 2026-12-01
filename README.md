# anemoi_zarr

Create an [anemoi-datasets](https://anemoi.readthedocs.io/projects/datasets/) compatible
Zarr store from NetCDF and CSV source datasets (e.g. ERA5, SMAP, TCCIP gridded
observations, Taipower CSV time series).

A YAML config lists the source folders, the variables (and pressure levels) to take from
each one, the time period, the output time step and the target grid. Every variable is
put on **one common lat/lon grid** and **one common time axis**, then written in the
anemoi layout together with per-variable statistics.

![overview](graphics/overview.png)

## Repository layout

```
anemoi_zarr/
├── config/
│   ├── default.yaml         # combined ERA5 + SMAP + TCCIP config
│   └── 1D/                  # per-dataset daily configs (era5, smap, tw-obs, taipower)
├── data/                    # local sample NetCDF / CSV files (git-ignored)
├── env/anemoi.yml           # conda environment
├── graphics/                # diagrams used in this README
└── src/
    ├── build_anemoi_zarr.py # unified entry point (dispatches .csv -> csv2anemoi, else nc2anemoi)
    ├── anemoi_common/       # shared config, grid, target, timeutils, writer, builder, cli
    ├── nc2anemoi/           # NetCDF reader & package entry point
    └── csv2anemoi/          # CSV reader & package entry point
```

| Package / Module | Responsibility |
|---|---|
| `build_anemoi_zarr.py` | Unified CLI entry point; routes each source by whether `pattern` ends with `.csv` |
| `anemoi_common/cli.py` | Shared CLI parsing and optional `anemoi.datasets.open_dataset` check |
| `anemoi_common/config.py` | Load / validate YAML, defaults, variable + pressure-level expansion, period & frequency parsing |
| `anemoi_common/builder.py` | Orchestration: build target, process every source, statistics, attributes |
| `anemoi_common/target.py` | Output time axis and grid (`Target` dataclass) |
| `anemoi_common/timeutils.py` | Decode NetCDF time axes (CF, `YYYYMMDD`, TCCIP `daily`), exclude leap days, align time |
| `anemoi_common/grid.py` | Target grid definition, longitude convention, regridding & scalar broadcasting |
| `anemoi_common/writer.py` | Zarr arrays, running statistics, anemoi attributes |
| `nc2anemoi/reader.py` | Find NetCDF files, select pressure levels, standardise `(time, lat, lon)`, concatenate |
| `csv2anemoi/reader.py` | Read CSV time series (`utf-8-sig`, `%` stripping), parse time column, concatenate |

## Installation

```bash
conda env create -f env/anemoi.yml
conda activate anemoi
```

Minimal requirements if you prefer pip: `numpy pandas xarray netCDF4 scipy "zarr>=3" pyyaml`
(`anemoi-datasets` is optional and only used to verify the result).

## Usage

Run from `src/` — relative `path:` entries in the config (e.g. `../data/`) and the
output Zarr are resolved against the current working directory.

```bash
cd src
# NetCDF or mixed NetCDF + CSV config
python build_anemoi_zarr.py ../config/default.yaml --overwrite
# CSV config (auto-dispatched when pattern ends with .csv)
python build_anemoi_zarr.py ../config/1D/taipower.yaml --overwrite

# Or invoke a specific package directly
python -m nc2anemoi ../config/1D/era5.yaml --overwrite
python -m csv2anemoi ../config/1D/taipower.yaml --overwrite
```

| Option | Description |
|---|---|
| `config` | YAML config file |
| `--overwrite` | Replace an existing output store |
| `--block N` | Time steps per write / statistics block (default `366`) |

The output is named automatically from the period, e.g. `anemoi_200101-200103.zarr`
(set `output:` in the config to override).

## Configuration

```yaml
# Time period (inclusive). YYYYMM or YYYYMMDD; "200103" as end = up to 2001-03-31.
period: ["200101", "200103"]

# Output time step; must be a fixed step (1D, 6h, 24h, ...).
frequency: 1D

grid:
  # Option A: use the grid of one source (index into `sources`)
  # reference: 0
  # Option B: explicit grid [start, stop, step], inclusive
  lat: [5, 40, 0.25]
  lon: [100, 140, 0.25]
  # Option C: crop the reference grid to [start, stop], keeping its native step
  # reference: 0
  # lat: [5, 40]
  # lon: [100, 140]
  method: linear            # default regrid method: linear | nearest

sources:
  - path: /lfs/archive/Reanalysis/ERA5/PRS/day/
    pattern:                # string or list of glob patterns inside `path`
      - "[qtuvz]/200[1-3]/ERA5_*.nc"
    variables:              # mapping var -> pressure levels (hPa)
      z: [500]
      t: [850]
      u: [850]
      v: [850]
      q: [850]
    level_coord: level      # name of the pressure coordinate (default "level")
    time_method: mean

  - path: /lfs/archive/Reanalysis/ERA5-Land/soil/
    pattern: "ERA5-Land_*.nc"
    variables: [swvl1, swvl2, swvl3]   # plain list for surface fields

  - path: /lfs/archive/TCCIP_data/grid/day/0.05deg/tavg/v1/
    pattern: "tavg.*.nc"
    variables: [temp]
    rename: {temp: tavg}

# Optional metadata stored in the Zarr attributes
description: "Anemoi Zarr for HeatSense"
licence: "unknown"
attribution: "TCCIP, ECMWF"
```

### Top-level keys

| Key | Required | Default | Description |
|---|---|---|---|
| `period` | yes | – | `[start, end]`, inclusive, `YYYYMM` / `YYYYMMDD` / ISO |
| `sources` | yes | – | List of source definitions (below) |
| `frequency` | no | `1D` | Output time step |
| `grid` | no | `{reference: 0}` | `reference: <index>` and/or `lat` / `lon` (see below) |
| `grid.method` | no | `linear` | Default regrid method for all sources |
| `output` | no | `anemoi_<start>-<end>.zarr` | Output path |
| `description`, `licence`, `attribution` | no | – | Copied into Zarr attributes |

### Grid options

| `grid` setting | Result |
|---|---|
| `reference: N` only | Full native grid of source `N` |
| `lat: [start, stop, step]`, `lon: [...]` | Regular grid with the given step |
| `reference: N`, `lat: [start, stop]`, `lon: [start, stop]` | Native grid of source `N` cropped to the bounds — **keeps the native step**, so source `N` is copied without interpolation |
| `lat` / `lon` with more than 3 values | Explicit coordinate lists (use single-element lists, e.g. `lat: [23.5]`, `lon: [121.0]`, for a 1×1 point grid) |

`lat` and `lon` are interpreted independently (e.g. `lat: [5, 40]`, `lon: [100, 140, 0.1]`).
Longitude bounds may use either `[-180, 180)` or `[0, 360)`; the reference grid is converted
to match. `reference` defaults to `0`.

### Source keys

| Key | Default | Description |
|---|---|---|
| `path` | – | Folder with NetCDF or CSV files |
| `pattern` | `"*.nc"` | Glob pattern or list of patterns (`**` = recursive). Patterns ending in `.csv` use `csv2anemoi` |
| `variables` | – | List of names, or mapping `name: [levels in hPa]` (`null` = no level) |
| `level_coord` | `level` | Pressure coordinate; units `hPa`/`mb` or `Pa` are supported (NetCDF only) |
| `time_coord` | `auto` | Time column name for CSV sources (auto-detects `time`/`valid_time`/`t`/`date`/`日期`) |
| `rename` | `{}` | Output names, keyed by source name (`temp: tavg`) or expanded name (`t_850: t850`) |
| `time_method` | `auto` | `auto`, `exact`, `ffill`, `nearest`, `interpolate`, `mean` |
| `regrid_method` | `grid.method` | `linear` or `nearest` |

Variables with pressure levels are expanded to `<name>_<level>` (e.g. `z_500`, `t_850`).
Output variable names must be unique across all sources — use `rename` to resolve clashes.

Example CSV source (`config/1D/taipower.yaml`):

```yaml
period: ["201101", "202512"]
frequency: 1D
grid:
  lat: [23.5]
  lon: [121.0]
sources:
  - path: ../data/
    pattern: "taipower_operating_reserve.csv"
    time_coord: "日期"
    variables: ["備轉容量(MW)"]
    rename: {"備轉容量(MW)": "power"}
```

## How it works

For each source, `builder.py` runs: **read → regrid → align time → write**, then computes
statistics and attributes once all sources are written.

### 1. Read (`nc2anemoi/reader.py`, `csv2anemoi/reader.py`)

![reader](graphics/reader.png)

For **NetCDF** sources (`nc2anemoi/reader.py`):

| Step | Function | What it does |
|---|---|---|
| 1 | `list_files()` | Find and sort the NetCDF files matching `path` + `pattern` (one or more globs) |
| 2 | `_read_file()` | Open each file, keep the requested variables, select pressure levels (`select_level()`), keep only time steps inside the period (plus a small buffer), excluding Feb 29 |
| 3 | `decode_time()` | Convert the file's time axis to a `pandas.DatetimeIndex` (see below) |
| 4 | `standardise()` | Rename dims to `(time, lat, lon)`, drop singleton dims, sort lat/lon ascending |
| 5 | `_combine()` | Concatenate the per-file pieces along `time`, sort and drop duplicate dates |

Files are opened with `decode_times=False`, and `_FillValue` / `missing_value` are masked to NaN.

For **CSV** sources (`csv2anemoi/reader.py`): reads `utf-8-sig` CSVs, parses the `time_coord` column, strips trailing `%` from percentage strings, excludes Feb 29, and returns a 1D `DataArray(time)` per variable.

### 2. Decode time (`timeutils.py`)

![timeutil](graphics/timeutil.png)

`decode_time()` tries, in order:

1. **Units contain `since`** → CF datetime decoding, e.g. ERA5
   `hours since 1900-01-01` (non-standard calendars are converted from cftime).
2. **Integer date format** → values in a plausible range are parsed as
   `YYYYMMDDHH`, `YYYYMMDD` or `YYYYMM`.
3. **Otherwise** → the values are treated as a step index within a year
   (e.g. TCCIP `units = "daily"`, 1..365): the **year is extracted from the file name**
   (`tavg.2001.daily…nc` → 2001) and the 0- or 1-based index is converted to dates
   (days by default; `hour…` / `month…` units give hourly / monthly steps).

### 3. Regrid (`anemoi_common/grid.py`)

Interpolate onto the target grid (`linear` / `nearest`); grids that already match are copied
unchanged; points outside a source domain become NaN. Longitudes are converted between
`[0, 360)` and `[-180, 180)` when needed. Scalar `(time,)` series from CSV sources are
broadcast across all `(lat, lon)` points of the target grid.

### 4. Align time (`timeutils.py`)

`align_time()` puts each variable on the output dates. Six methods are supported
(set per source with `time_method`):

| Method | What it does | Typical use |
|---|---|---|
| `auto` | Choose automatically (see below) | General case (default) |
| `exact` | Match identical timestamps only; others become NaN | Daily → Daily |
| `nearest` | Take the closest timestamp (within ± half an output step) | Timestamps slightly offset |
| `ffill` | Carry the previous value forward | Monthly → Daily |
| `interpolate` | Linear interpolation in time | Low-frequency, continuous variables |
| `mean` | Average all source steps within each output step | Hourly → Daily |

#### How `auto` chooses

```python
if src_step > step * 1.01:
    return "ffill"   # source coarser than output
if src_step < step * 0.99:
    return "mean"    # source finer than output
return "exact"       # same frequency
```

- `src_step`: median time interval of the source data
- `step`: time interval of the output dataset (`frequency`)

#### Conversion between frequencies

![time_freq_convert](graphics/time_freq_convert.png)

- **A. Hourly → Daily (`mean`)** – the 24 hourly values 00:00–23:00 are averaged into one
  daily value (bins are left-closed and labelled with the start of the day).
- **B. Monthly → Daily (`ffill`)** – every day of a month gets that month's value
  (Jan 0.25 → 31 daily values of 0.25; Feb 0.30 → 28 daily values of 0.30).
- **C. Daily → Daily (`exact`)** – one-to-one matching by date; a missing source date
  stays NaN in the output.

#### `ffill` in detail

![ffill](graphics/ffill.png)

Example: soil moisture observed every 3 days, output frequency daily.

| Date | Original | After `ffill` |
|---|---|---|
| 01/01 | 0.30 | 0.30 |
| 01/02 | NaN | 0.30 |
| 01/03 | NaN | 0.30 |
| 01/04 | 0.40 | 0.40 |
| 01/05 | NaN | 0.40 |
| 01/06 | NaN | 0.40 |
| 01/07 | 0.25 | 0.25 |
| 01/08 | NaN | 0.25 |
| 01/09 | NaN | 0.25 |

`ffill` does not compute new values; it carries the last available value forward, so the
result is a stepwise time series. Values are only carried up to `1.5 × src_step` past the
last source timestamp, so a gap at the end of the source data stays NaN instead of being
filled indefinitely.

### 5. Write (`writer.py`)

Variables are flattened to `(time, cell)` and written into `data`; then NaN-aware
statistics and the anemoi attributes are added and the metadata is consolidated.

## Output layout

| Array | Shape | Type |
|---|---|---|
| `data` | `(time, variable, ensemble=1, cell)` | float32, chunk = one date |
| `dates` | `(time,)` | datetime64[s] |
| `latitudes`, `longitudes` | `(cell,)` | float64, `cell = ilat * nlon + ilon` |
| `mean`, `stdev`, `minimum`, `maximum`, `sums`, `squares`, `count`, `has_nans` | `(variable,)` | NaN-aware statistics |

Attributes include `variables`, `name_to_index`, `variables_metadata` (source, units,
pressure level, methods used), `frequency`, `resolution`, `field_shape`, `flatten_grid`,
`start_date` / `end_date`, `allow_nans` and the full `recipe` (config).

Quick check:

```python
from anemoi.datasets import open_dataset
ds = open_dataset("anemoi_200101-200103.zarr")
print(ds.shape, ds.variables, ds.frequency, ds.field_shape)
```

## Notes

- Leap days (`02-29`) are excluded from both the target date axis and the source readers.
- Variables with an extra non-singleton dimension (other than the selected pressure level)
  raise an error — select a single level first.
- Regridding is point interpolation (`linear` / `nearest`), not conservative. When going
  from a fine to a coarse grid (e.g. TCCIP 0.05° → 0.25°) values are sampled, not
  area-averaged; pre-average the source if area means matter.
- NaNs (e.g. ocean points in ERA5-Land or TCCIP) are kept; `allow_nans` is set accordingly.
  Dates that are entirely NaN for a variable are logged as warnings.
