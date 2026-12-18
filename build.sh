#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}
bt="$sdk/build-tools/${BUILD_TOOLS:-35.0.0}"
android="$sdk/platforms/android-35/android.jar"
key=${ANDROID_USER_HOME:-$HOME/.android}/debug.keystore
[[ -x "$bt/aapt2" && -f "$android" ]] || { echo "Need Android SDK platform 35 and build tools 35.0.0" >&2; exit 1; }
export PATH="${JAVA_HOME:+$JAVA_HOME/bin:}$PATH"
mkdir -p build
tmp=$(mktemp -d build/apk.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/classes"
"$bt/aapt2" compile --dir app/res -o "$tmp/res.zip"
"$bt/aapt2" link -I "$android" --manifest app/AndroidManifest.xml -o "$tmp/base.apk" "$tmp/res.zip"
javac --release 11 -encoding UTF-8 -classpath "$android" -d "$tmp/classes" app/src/dev/phonedictate/*.java
"$bt/d8" --lib "$android" --min-api 26 --output "$tmp" "$tmp"/classes/dev/phonedictate/*.class
(cd "$tmp" && zip -q base.apk classes.dex)
"$bt/zipalign" -f 4 "$tmp/base.apk" "$tmp/aligned.apk"
if [[ ! -f "$key" ]]; then
  mkdir -p "$(dirname "$key")"
  keytool -genkeypair -keystore "$key" -alias androiddebugkey -storepass android -keypass android \
    -dname "CN=Android Debug,O=Android,C=US" -keyalg RSA -validity 10000
fi
"$bt/apksigner" sign --ks "$key" --ks-pass pass:android --ks-key-alias androiddebugkey \
  --out build/phone-dictate.apk "$tmp/aligned.apk"
"$bt/apksigner" verify build/phone-dictate.apk
