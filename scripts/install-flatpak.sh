#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MOD_DIR="${FREECAD_MOD_DIR:-${HOME}/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1/Mod}"
TARGET="${MOD_DIR}/Gears"

mkdir -p "${MOD_DIR}"

if [[ -L "${TARGET}" || -e "${TARGET}" ]]; then
  rm -rf "${TARGET}"
fi

ln -s "${ROOT}" "${TARGET}"
echo "Linked ${ROOT} -> ${TARGET}"
echo "Restart FreeCAD, then switch to the Gears workbench."
