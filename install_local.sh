#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
install_root="${XDG_DATA_HOME:-${HOME}/.local/share}/exam-simulator"
bin_dir="${XDG_BIN_HOME:-${HOME}/.local/bin}"
venv_dir="${install_root}/venv"

python3 - <<'PY'
import sys
if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12 or newer is required")
PY

python3 -m venv "${venv_dir}"
"${venv_dir}/bin/python" -m pip install --upgrade pip
"${venv_dir}/bin/python" -m pip install "${project_dir}"

mkdir -p "${bin_dir}"
for command in examshell grademe status finish finished exam-import-subjects exam-reset; do
    ln -sfn "${venv_dir}/bin/${command}" "${bin_dir}/${command}"
done

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    docker build -t exam-simulator-runner:latest "${project_dir}/docker"
else
    echo "WARNING: Docker is not active; grading remains disabled by default." >&2
    echo "Start Docker and build: docker build -t exam-simulator-runner:latest ${project_dir}/docker" >&2
fi

echo "Installed commands in ${bin_dir}"
case ":${PATH}:" in
    *":${bin_dir}:"*) ;;
    *) echo "Add ${bin_dir} to PATH before using the simulator." ;;
esac
