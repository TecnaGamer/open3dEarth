#!/bin/bash
# TOOLS-1: 3dfier v1.5.0 (GPL-3.0, external process) on current BGT layers + AHN4 sub-tile 37HN1_08.
# The official linux bundle segfaults in ld.so on this system (bundled glibc; also with glibc/libstdc++ removed from
# the bundle path); this script runs the binary built from the v1.5.0 tag with the pixi cxxbuild env (tools/eval/build_cxx.sh).
set -u
B=/home/tecnagamer/open3dearth-data/build/tools1/cxx/3dfier-v1.5.0/3dfier
O=/home/tecnagamer/open3dearth-data/build/tools1/3dfier; tag=${1:-run_a}
. /home/tecnagamer/open3dearth-data/envs/pixi/env.sh
MEAS="/home/tecnagamer/open3dearth-data/envs/py/bin/python -I /home/tecnagamer/Documents/open3dearth/tools/eval/measure.py"
cd $O && nice -n 19 $MEAS $O/$tag.measure.json -- pixi run --manifest-path /home/tecnagamer/open3dearth-data/envs/cxxbuild/pixi.toml \
  $B $O/config.yml --CityJSON $O/$tag.city.json --OBJ $O/$tag.obj > $O/$tag.log 2>&1
echo "$tag exit=$?"; ls -la $O/$tag.city.json $O/$tag.obj 2>&1; sha256sum $O/$tag.city.json $O/$tag.obj 2>/dev/null
