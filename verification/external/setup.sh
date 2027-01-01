#!/bin/bash
# Fetches and builds the two decoders outside sigrok into verification/ext (not committed). Needs git, g++, cmake, make.
set -e
cd "$(dirname "$0")/.."; mkdir -p ext; cd ext
get() { [ -d "$1" ] || git clone -q "$2" "$1"; git -C "$1" checkout -q "$3"; }
get ir https://github.com/crankyoldgit/IRremoteESP8266 1e2f0f3
get rtl_433 https://github.com/merbanan/rtl_433 88b752d
g++ -O1 -w -std=gnu++11 -DUNIT_TEST -D_IR_LOCALE_=en-AU -Iir/src -Iir/test ../external/irdec.cpp ir/src/IR*.cpp ir/src/ir_*.cpp -o irdec
mkdir -p rtlb; cd rtlb; cmake ../rtl_433 -DENABLE_SOAPYSDR=OFF -DENABLE_RTLSDR=OFF -DENABLE_OPENSSL=OFF -DBUILD_TESTING=OFF > cmake.log; make -j2 > make.log 2>&1
echo "external decoders ready"
