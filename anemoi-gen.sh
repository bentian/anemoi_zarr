FREQ=1h

cd src

python build_anemoi_zarr.py ../config/$FREQ/era5-land.yaml
python build_anemoi_zarr.py ../config/$FREQ/tw-obs.yaml
python build_anemoi_zarr.py ../config/$FREQ/era5.yaml
