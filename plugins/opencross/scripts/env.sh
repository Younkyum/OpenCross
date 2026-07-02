#!/usr/bin/env bash
# env.sh — source this file to apply JAVA_HOME / ANDROID_HOME fallbacks.
# NOTE: check_parity.py의 _build_env()가 같은 폴백 경로를 파이썬 쪽에 중복 보유한다.
# 경로를 바꾸면 두 곳을 함께 수정할 것.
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
