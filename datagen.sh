# Cleanup
rm -rf output/
mkdir output

# Generate data
cd src/

python build_anemoi_zarr.py ../config/1D/tw-obs.yaml --overwrite
python build_anemoi_zarr.py ../config/1D/taipower.yaml --overwrite
python build_anemoi_zarr.py ../config/1D/smap.yaml --overwrite
# python build_anemoi_zarr.py ../config/1D/era5.yaml

mv *.zarr ../output