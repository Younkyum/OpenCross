#!/usr/bin/env bash
# env.sh — source this file to apply JAVA_HOME / ANDROID_HOME fallbacks.
# NOTE: check_parity.py's _build_env() duplicates the same fallback paths on the
# Python side. If you change a path, update both places together.
# Used by OpenCross scripts that run L3 builds (xcodebuild / gradlew).
#
# Usage:
#   source "$(dirname "$0")/env.sh"

if [ -z "${JAVA_HOME:-}" ]; then
    _OC_JBR="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
    if [ -d "$_OC_JBR" ]; then
        export JAVA_HOME="$_OC_JBR"
    fi
    unset _OC_JBR
fi

if [ -z "${ANDROID_HOME:-}" ]; then
    _OC_ANDROID_SDK="$HOME/Library/Android/sdk"
    if [ -d "$_OC_ANDROID_SDK" ]; then
        export ANDROID_HOME="$_OC_ANDROID_SDK"
    fi
    unset _OC_ANDROID_SDK
fi
