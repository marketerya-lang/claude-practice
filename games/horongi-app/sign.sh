#!/bin/bash
# 스토어에 올릴 앱 파일(.aab)을 만들고 서명해요. 비밀번호는 이 터미널에서 직접 입력해요.
# 처음 한 번은 서명 키(upload.keystore)를 만들어요. 이 파일과 비밀번호는 꼭 따로 백업하세요.
set -e
cd "$(dirname "$0")"
export PATH=$HOME/.local/node/bin:$PATH
export JAVA_HOME=$(ls -d ~/.local/jdk/jdk-21* | head -1) ANDROID_HOME=$HOME/.bubblewrap/android_sdk
KS=upload.keystore
if [ ! -f "$KS" ]; then
  echo "== 서명 키 만들기 (처음 한 번만) =="
  "$JAVA_HOME/bin/keytool" -genkeypair -v -keystore "$KS" -alias upload -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Horongi Studio, O=Horongi Studio, C=KR"
fi
bash build_app.sh
npx cap sync android
(cd android && ./gradlew bundleRelease --no-daemon -q)
cp android/app/build/outputs/bundle/release/app-release.aab horongi.aab
echo "== 서명 =="
"$JAVA_HOME/bin/jarsigner" -keystore "$KS" -sigalg SHA256withRSA -digestalg SHA-256 horongi.aab upload
"$JAVA_HOME/bin/jarsigner" -verify horongi.aab | tail -1
echo "완료: $(pwd)/horongi.aab  ← 이 파일을 Play Console에 올려요"
