#!/bin/bash
# TOOLS-1: build a C++ tool from cache/tools1/src/<srcdir> with the pixi cxxbuild env (conda-forge toolchain), -j6, nice 19.
# Usage: build_cxx.sh <srcdir> [extra cmake args...]. Build dir: build/tools1/cxx/<srcdir>. Logs: build/tools1/cxx/<srcdir>.{configure,build}.log
set -u
SRC=/home/tecnagamer/open3dearth-data/cache/tools1/src/$1; shift
B=/home/tecnagamer/open3dearth-data/build/tools1/cxx/$(basename $SRC); mkdir -p $B
. /home/tecnagamer/open3dearth-data/envs/pixi/env.sh
M=/home/tecnagamer/open3dearth-data/envs/cxxbuild/pixi.toml
MEAS="/home/tecnagamer/open3dearth-data/envs/py/bin/python -I /home/tecnagamer/Documents/open3dearth/tools/eval/measure.py"
nice -n 19 pixi run --manifest-path $M bash -c "cmake -S $SRC -B $B -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=\$CONDA_PREFIX $*" > $B.configure.log 2>&1
echo "configure exit=$?"; tail -3 $B.configure.log
nice -n 19 $MEAS $B.build.measure.json -- pixi run --manifest-path $M ninja -C $B -j 6 > $B.build.log 2>&1
echo "build exit=$?"; grep -E "error|Error" $B.build.log | head -15; tail -2 $B.build.log
