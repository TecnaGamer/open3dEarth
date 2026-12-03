#!/bin/bash
# TOOLS-1: Roofer (official linux binaries, GPL-3.0, external process) on BAG footprints + AHN4 sub-tile 37HN1_08.
# Runs: v1.1.0-beta.2 -j6 x2, -j2 x1 ; v1.0.0 -j6 x2. Outputs CityJSONSeq into build/tools1/roofer/<run>/.
set -u
O=/home/tecnagamer/open3dearth-data/build/tools1/roofer; E=/home/tecnagamer/open3dearth-data/envs/roofer
LAZ=/home/tecnagamer/open3dearth-data/cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ; FP=$O/footprints.geojson
MEAS="/home/tecnagamer/open3dearth-data/envs/py/bin/python -I /home/tecnagamer/Documents/open3dearth/tools/eval/measure.py"
export PROJ_NETWORK=OFF
r() { # tag version jobs
  rm -rf $O/$1; mkdir -p $O/$1
  PROJ_DATA=$E/$2/share/proj GDAL_DATA=$E/$2/share/gdal nice -n 19 $MEAS $O/$1.measure.json -- $E/$2/bin/roofer -j $3 --lod12 --lod13 --lod22 \
    --id-attribute identificatie --srs EPSG:28992 --box 92300 435400 93000 436250 $LAZ $FP $O/$1 > $O/$1.log 2>&1
  echo "$1 exit=$? files=$(find $O/$1 -type f | wc -l) bytes=$(du -sb $O/$1 | cut -f1)"
}
r b2_j6_a v1.1.0-beta.2 6
r b2_j6_b v1.1.0-beta.2 6
r b2_j2   v1.1.0-beta.2 2
r v100_j6_a v1.0.0 6
r v100_j6_b v1.0.0 6
