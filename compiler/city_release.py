"""Shared declaration for the registered Baltimore release without vegetation observations."""
from .build import OPTIONAL_RELEASE_FILES

ABSENCE = dict(observation="veg_obs", reason="No vegetation observations for Baltimore City",
               products=list(OPTIONAL_RELEASE_FILES))
INPUTS = {"dtm": "dem", "lidar_surface": "lidar_surface", "osm": "osm", "shore_obs": "shore_obs"}


def declared(region, profile, params, names):
    return (region == "baltimore_city" and profile == "generic" and params.get("instances") is False
            and params.get("city_m3v_absence") == ABSENCE and sorted(names) == sorted(INPUTS))
