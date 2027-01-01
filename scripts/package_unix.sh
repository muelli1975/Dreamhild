#!/usr/bin/env bash
# Use the portable Python and ComfyUI baselines from RestoRenate 1.6.
set -euo pipefail
root=$1
case "$(uname -s):$(uname -m)" in
    Linux:x86_64)
        platform=x86_64-unknown-linux-gnu
        python_sha=6a9e62dad033790aef722dbd370e0ce76ce17b73627ba3ae679f537049350b39
        metal=OFF
        ;;
    Darwin:arm64)
        platform=aarch64-apple-darwin
        python_sha=2f11b8aa3726bdbd87dd9eb76568412faddf4f47e26913fa45d6a2e424972acd
        metal=ON
        export MACOSX_DEPLOYMENT_TARGET=15.0
        ;;
    *) echo "Unsupported platform: $(uname -s):$(uname -m)" >&2; exit 1 ;;
esac
mkdir -p "$root"
root=$(cd "$root" && pwd)
mkdir -p "$root/_internal/tools" "$root/runtime"
cp Start.sh "$root/"
cp -r assets vendor notices "$root/_internal/"
cp src/dreamhild/*.py constraints-comfy-unix.txt "$root/_internal/"
mkdir -p "$root/_internal/docs"
cp docs/model-licenses.md docs/embeddings.md docs/upscaler-licenses.md docs/generation-models.md docs/platform-compatibility.md "$root/_internal/docs/"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
curl -fLS --retry 3 "https://github.com/astral-sh/python-build-standalone/releases/download/20261110/cpython-3.12.16%2B20261110-$platform-install_only_stripped.tar.gz" -o "$stage/python.tar.gz"
printf '%s  %s\n' "$python_sha" "$stage/python.tar.gz" | shasum -a 256 -c -
tar -xzf "$stage/python.tar.gz" -C "$root/runtime"
python="$root/runtime/python/bin/python3.12"
"$python" -I -m pip --isolated --disable-pip-version-check install --no-cache-dir --only-binary=:all: --no-binary=langdetect --index-url https://pypi.org/simple -r requirements-unix.txt
"$python" -I -B -m pip --isolated --disable-pip-version-check check
"$python" -I -c 'import tkinter, customtkinter, numpy, websocket, langdetect; from PIL import Image'
comfy_commit=$("$python" -I -c 'import ast; from pathlib import Path; print(next(ast.literal_eval(n.value) for n in ast.parse(Path("src/dreamhild/platform_runtime.py").read_bytes()).body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "COMFY_COMMIT" for t in n.targets)))')
git init --quiet "$stage/comfy"
git -C "$stage/comfy" fetch --quiet --depth=1 https://github.com/Comfy-Org/ComfyUI.git "$comfy_commit"
mkdir "$root/_internal/vendor/ComfyUI"
git -C "$stage/comfy" archive --format=tar "$comfy_commit" | tar -xf - -C "$root/_internal/vendor/ComfyUI"
# Same llama.cpp build tag as Windows. Native portable CPU server; Apple Metal
# engine is compiled in but not exposed for the assistant until inference is tested.
git clone --quiet --depth=1 --branch b13171 https://github.com/ggml-org/llama.cpp.git "$stage/llama"
git -C "$stage/llama" rev-parse HEAD > "$root/_internal/tools/llama-source-commit.txt"
cmake -S "$stage/llama" -B "$stage/llama/build" -DCMAKE_BUILD_TYPE=Release \
    -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DGGML_METAL="$metal" \
    -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=ON \
    -DLLAMA_BUILD_SERVER=ON -DLLAMA_CURL=OFF
cmake --build "$stage/llama/build" --config Release --target llama-server --parallel 3
cp "$stage/llama/build/bin/llama-server" "$root/_internal/tools/"
cp "$stage/llama/LICENSE" "$root/_internal/notices/llama.cpp-LICENSE.txt"
"$root/_internal/tools/llama-server" --version
"$python" -I src/dreamhild/release_notices.py "$root/_internal/notices/runtime"
"$python" -I scripts/bundle_unix_data.py "$root"
chmod +x "$root/Start.sh"
if [[ $(uname -s) == Darwin ]]; then
    bundle="$root/Dreamhild.app/Contents"
    mkdir -p "$bundle/MacOS" "$bundle/Resources"
    cp scripts/macos/Info.plist "$bundle/"
    printf '%s\n' '#!/bin/bash' 'exec "$(dirname -- "$0")/../../../Start.sh" "$@"' > "$bundle/MacOS/Dreamhild"
    chmod +x "$bundle/MacOS/Dreamhild"
    "$python" -I -c 'from PIL import Image; import sys; Image.open(sys.argv[1]).save(sys.argv[2])' scripts/macos/dreamhild.png "$bundle/Resources/Dreamhild.icns"
    codesign --force --sign - "$root/Dreamhild.app"
fi
python3 scripts/portable_layout.py "$root" --install
