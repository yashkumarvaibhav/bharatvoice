cd "$HOME/Crypto_Paper_2/aureka" || exit 1
export HOME="$PWD" XDG_CACHE_HOME="$PWD/cache" TMPDIR="$PWD/tmp"
export UV_CACHE_DIR="$PWD/cache/uv" UV_PYTHON_INSTALL_DIR="$PWD/python"
export PIP_CACHE_DIR="$PWD/cache/pip" HF_HOME="$PWD/cache/huggingface"
export CUDA_CACHE_PATH="$PWD/cache/cuda" TORCH_HOME="$PWD/cache/torch"
export PATH="$PWD/bin:$PWD/.venv/bin:$PATH"
mkdir -p "$TMPDIR" "$PWD/bin"
umask 077
