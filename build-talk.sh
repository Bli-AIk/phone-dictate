#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}
android="$sdk/platforms/android-35/android.jar"
export PATH="${JAVA_HOME:+$JAVA_HOME/bin:}$PATH"
mkdir -p build/talk
javac --release 11 -classpath "$android" -d build/talk talk/Talk.java
"$sdk/build-tools/${BUILD_TOOLS:-35.0.0}/d8" --lib "$android" --min-api 30 --output build/talk.jar build/talk/dev/phonedictate/Talk*.class
