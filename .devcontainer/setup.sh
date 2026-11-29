#!/usr/bin/env bash
# Everything needed to build and check this repository:
#   - CadQuery, for the model, the motion planner and the collision checker
#   - ruff, the Python static checker
#   - markdownlint-cli2, the Markdown static checker
#
# The OpenCascade system libraries come with the image (.devcontainer/Dockerfile);
# this runs as builder, without sudo. The documentation site needs nothing here:
# actions/jekyll-build-pages brings its own github-pages gem set.
set -euo pipefail

# Python 3.12, which the CAD lock is compiled for, from uv; the packages from the
# shared uv cache. --allow-existing keeps a rebuilt container's .venv usable.
uv venv --quiet --allow-existing --python 3.12 .venv

# CadQuery, locked with hashes by cad/requirements.txt; the wheels carry the
# OpenCascade kernel. Wheels only, so that installing a package never runs its
# setup script.
uv pip install --python .venv --only-binary :all: --require-hashes -r cad/requirements.txt

# The version CI lints with (.github/workflows/ci.yml).
uv pip install --python .venv --only-binary :all: ruff==0.16.6

# Into ~/.local, which is on the PATH (devcontainer.json): builder cannot write
# to the global npm prefix, and nothing here needs it to.
NPM_CONFIG_PREFIX="${HOME}/.local" npm install --global --ignore-scripts --silent markdownlint-cli2@0.23.2

# Prove the OpenCascade kernel actually loads, not just that the wheel unpacked.
.venv/bin/python -c "import cadquery; print('cadquery', cadquery.__version__)"
.venv/bin/python -c "import cadquery as cq; print('kernel ok, test volume', cq.Workplane('XY').box(1,1,1).val().Volume())"
.venv/bin/ruff --version
"${HOME}/.local/bin/markdownlint-cli2" --version
