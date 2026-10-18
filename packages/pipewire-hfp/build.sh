#!/bin/sh
set -eu
# Run inside the matching Fedora build container. No host packages are installed.
meson setup build --reconfigure --prefix=/usr --libdir=lib64 --buildtype=release -Dauto_features=disabled \
    -Ddbus=enabled -Dbluez5=enabled -Dbluez5-backend-hfp-native=enabled \
    -Dbluez5-backend-hsp-native=enabled -Dbluez5-codec-lc3=enabled \
    -Dbluez5-plc-spandsp=enabled -Dlibusb=enabled -Dsession-managers=[]
ninja -C build spa/plugins/bluez5/libspa-bluez5.so
