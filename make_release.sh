#!/bin/bash
set -e

cd "$(dirname "$0")"
mkdir -p releases
rm -f releases/pihole_v6.zip

# The files must be at the root of the zip, it is extracted into custom_components/pihole_v6
cd custom_components/pihole_v6
zip -r ../../releases/pihole_v6.zip . -x "*.DS_Store" "*__pycache__*"
