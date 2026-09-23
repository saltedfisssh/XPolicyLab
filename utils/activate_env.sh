#!/usr/bin/env bash
# Source, then xpl_activate_env ENV_REF BASE_DIR [DEPLOY_YAML].
# A Conda name keeps the old behavior. A venv/project path selects Python
# directly. "uv" reads policy_uv_env_path from deploy.yml, defaulting to BASE_DIR.
xpl_resolve_venv() {
    local ref="$1" base="${2:-$PWD}" config="${3:-}" resolver
    if [[ "$ref" == uv ]]; then
        ref=.
        if [[ -n "$config" && -f "$config" ]]; then
            resolver="${ROBODOJO_PYTHON:-python3}"
            ref="$("$resolver" - "$config" <<'PY'
from pathlib import Path
import sys
import yaml
cfg = yaml.safe_load(Path(sys.argv[1]).read_text()) or {}
print(cfg.get("policy_uv_env_path") or ".")
PY
)" || return 1
        fi
    fi
    [[ "$ref" != '~/'* ]] || ref="$HOME/${ref:2}"
    [[ "$ref" == /* ]] || ref="$base/$ref"
    if [[ ! -f "$ref/pyvenv.cfg" && -f "$ref/.venv/pyvenv.cfg" ]]; then
        ref="$ref/.venv"
    fi
    if [[ ! -f "$ref/pyvenv.cfg" || ! -x "$ref/bin/python" ]]; then
        printf '[env] Virtual environment missing: %s\n' "$ref" >&2
        return 1
    fi
    (cd "$ref" && pwd)
}

xpl_activate_env() {
    local ref="$1" base="${2:-$PWD}" config="${3:-}" env_dir conda_exe
    if [[ "$ref" == uv || "$ref" == */* || "$ref" == .venv || "$ref" == . || -d "$base/$ref" ]]; then
        env_dir="$(xpl_resolve_venv "$ref" "$base" "$config")" || return 1
        unset PYTHONHOME CONDA_PREFIX CONDA_DEFAULT_ENV
        export VIRTUAL_ENV="$env_dir" PATH="$env_dir/bin:$PATH" PYTHONNOUSERSITE=1
        export XPL_ENV_PYTHON="$env_dir/bin/python"
        hash -r
        printf '[env] Virtual environment: %s\n' "$env_dir" >&2
    else
        conda_exe="${CONDA_EXE:-$(command -v conda || true)}"
        [[ -n "$conda_exe" ]] || conda_exe=/opt/conda/bin/conda
        if ! command -v "$conda_exe" >/dev/null 2>&1; then
            printf '[env] Conda unavailable for %s; pass uv or a venv/project path.\n' "$ref" >&2
            return 1
        fi
        local conda_base
        conda_base="$("$conda_exe" info --base)" || return 1
        source "$conda_base/etc/profile.d/conda.sh" || return 1
        unset VIRTUAL_ENV
        conda activate "$ref" || return 1
        export XPL_ENV_PYTHON="$(command -v python)"
    fi
}
