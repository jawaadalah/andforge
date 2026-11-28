#!/bin/bash
set -e
TC=~/workspace/kompres400/tools/tc
export JAVA_HOME=$TC/jdk PATH=$TC/jdk/bin:$PATH
BT=$TC/sdk/build-tools/34.0.0
AJAR=$TC/sdk/platforms/android-34/android.jar
cd "$(dirname "$0")"
rm -rf build && mkdir -p build/classes build/dex
$BT/aapt2 compile --dir res -o build/res.zip
$BT/aapt2 link -I $AJAR --manifest AndroidManifest.xml --java build/gen -o build/unsigned.apk build/res.zip
javac -encoding UTF-8 --release 11 -classpath $AJAR -d build/classes $(find src build/gen -name "*.java")
$BT/d8 --min-api 26 --lib $AJAR --output build/dex $(find build/classes -name "*.class")
cp build/dex/classes.dex build/classes.dex && cd build && zip -q unsigned.apk classes.dex && rm classes.dex && cd ..
$BT/zipalign -p -f 4 build/unsigned.apk build/aligned.apk
if [ ! -f build/andforge.keystore ]; then
  keytool -genkeypair -keystore build/andforge.keystore -alias andforge -keyalg RSA -keysize 2048 -validity 10950 -storepass andforge -keypass andforge -dname "CN=AndForge,O=Jawaadalah,C=ID" >/dev/null 2>&1
fi
$BT/apksigner sign --ks build/andforge.keystore --ks-pass pass:andforge --key-pass pass:andforge --out "andforge v1.0.0.apk" build/aligned.apk
$BT/apksigner verify --print-certs "andforge v1.0.0.apk" | head -2
$BT/aapt2 dump badging "andforge v1.0.0.apk" | head -4
ls -la "andforge v1.0.0.apk"
