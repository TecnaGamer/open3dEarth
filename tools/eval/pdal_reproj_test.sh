#!/bin/bash
# TOOLS-1: does PDAL honour the official datum grids? Runs PDAL filters.reprojection / filters.projpipeline on 2 points
# (Rotterdam RD+NAP, Bergen UTM33+NN2000) with PROJ_NETWORK=OFF (grids absent locally) and ON (PROJ CDN, cached under
# build/tools1/reproj/projcache, NOT ~/.local). Grid ownership is GEO-1's; nothing is installed into the PDAL env.
set -u
O=/home/tecnagamer/open3dearth-data/build/tools1/reproj; rm -rf $O/projcache; mkdir -p $O/projcache
. /home/tecnagamer/open3dearth-data/envs/pixi/env.sh
P=/home/tecnagamer/open3dearth-data/envs/pdal/.pixi/envs/default
# NOTE: `pixi run` activation (conda-forge proj4-activate.sh) FORCES PROJ_NETWORK=ON unless proj-data is installed,
# overriding the caller. So PDAL is invoked directly with an explicit environment instead.
export PROJ_DATA=$P/share/proj GDAL_DATA=$P/share/gdal PDAL_DRIVER_PATH=$P/lib LD_LIBRARY_PATH=$P/lib
export PROJ_USER_WRITABLE_DIRECTORY=$O/projcache
printf "X,Y,Z\n92900,436000,15.0\n" > $O/rd.csv
printf "X,Y,Z\n-31170,6733600,50.0\n" > $O/no.csv
run() { # tag net in_srs out_srs csv [pipeline]
  local tag=$1 net=$2 ins=$3 outs=$4 csv=$5 pl=${6:-}
  if [ -z "$pl" ]; then st="{\"type\":\"filters.reprojection\",\"in_srs\":\"$ins\",\"out_srs\":\"$outs\"}";
  else st="{\"type\":\"filters.projpipeline\",\"coord_op\":\"$pl\"}"; fi
  echo "{\"pipeline\":[{\"type\":\"readers.text\",\"filename\":\"$O/$csv\"},$st,{\"type\":\"writers.text\",\"filename\":\"$O/$tag.out.csv\",\"precision\":9,\"order\":\"X,Y,Z\",\"keep_unspecified\":false}]}" > $O/$tag.pipeline.json
  PROJ_NETWORK=$net PROJ_DEBUG=2 $P/bin/pdal pipeline $O/$tag.pipeline.json > $O/$tag.log 2>&1; echo "$tag exit=$? $(tail -1 $O/$tag.out.csv 2>/dev/null)"
}
run rd_off OFF EPSG:28992+5709 EPSG:4937 rd.csv
run rd_on  ON  EPSG:28992+5709 EPSG:4937 rd.csv
run no_off OFF EPSG:25833+5941 EPSG:4937 no.csv
run no_on  ON  EPSG:25833+5941 EPSG:4937 no.csv
# explicit grid pipeline: must FAIL when the grid is absent instead of falling back
PL_NL="+proj=pipeline +step +inv +proj=sterea +lat_0=52.1561605555556 +lon_0=5.38763888888889 +k=0.9999079 +x_0=155000 +y_0=463000 +ellps=bessel +step +proj=hgridshift +grids=nl_nsgi_rdtrans2018.tif +step +proj=vgridshift +grids=nl_nsgi_nlgeo2018.tif +multiplier=1 +step +proj=unitconvert +xy_in=rad +xy_out=deg"
run rd_pl_off OFF "" "" rd.csv "$PL_NL"
run rd_pl_on  ON  "" "" rd.csv "$PL_NL"
grep -hoE "(Using|using) [^ ]*\.tif|nl_nsgi[a-z0-9_]*\.tif|no_kv[a-zA-Z0-9_]*\.tif|[Bb]allpark[^\"]{0,60}|Cannot open[^\"]{0,80}|not found[^\"]{0,60}" $O/*.log | sort | uniq -c | head -30
ls -la $O/projcache
