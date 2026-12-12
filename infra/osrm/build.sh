#!/usr/bin/env bash
# Build a separate immutable road graph per profile from a supplied local OSM extract.
set -euo pipefail
REGION="${1:-indonesia}"
PROFILE="${2:-foot}"
case "$PROFILE" in car|foot) LUA="$PROFILE.lua" ;; bike) LUA="bicycle.lua" ;; *) echo "Profile must be foot, bike or car" >&2; exit 2 ;; esac
cd "$(dirname "$0")/regions"
SOURCE="${REGION}-latest.osm.pbf"
if [ ! -f "$SOURCE" ]; then
  if [ "$REGION" != indonesia ]; then
    echo "Place ${SOURCE} in infra/osrm/regions first." >&2; exit 2
  fi
  curl --fail -L -o "${SOURCE}.tmp" "https://download.geofabrik.de/asia/indonesia-latest.osm.pbf"
  mv "${SOURCE}.tmp" "$SOURCE"
fi
mkdir -p "$PROFILE"
# Keep one graph per mode; never overwrite a foot graph with car data.
cp "$SOURCE" "$PROFILE/map.osm.pbf"
LUA_PATH="/opt/$LUA"
if [ ! -f "$LUA_PATH" ]; then LUA_PATH="/opt/profiles/$LUA"; fi
osrm-extract -p "$LUA_PATH" "$PROFILE/map.osm.pbf"
osrm-partition "$PROFILE/map.osrm"
osrm-customize "$PROFILE/map.osrm"
echo "Graph ready: $PROFILE/map.osrm"
