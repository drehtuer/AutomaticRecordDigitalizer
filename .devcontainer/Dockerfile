# The shared python build container (github.com/drehtuer/BuildContainers) plus
# the system libraries OpenCascade, which CadQuery wraps, loads at import
# time. Nothing else in the other repositories needs them, so they are a thin
# layer here rather than part of the shared image.
#
# CI builds the collision check in this same container (devcontainers/ci in
# .github/workflows/ci.yml), so a failure there reproduces here.
FROM ghcr.io/drehtuer/python:latest@sha256:52dc4d3cdd6ea9ab985c579701d3390ea0f40181bdbb440ed61974f7f5d974a2

# Installing needs root; the image goes back to builder at the end.
# hadolint ignore=DL3002
USER root

# hadolint ignore=DL3008
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        libgl1 \
        libglu1-mesa \
        libxcursor1 \
        libxft2 \
        libxi6 \
        libxinerama1 \
        libxrender1 \
 && rm -rf /var/lib/apt/lists/* \
 # The mount point of the shared uv-cache volume. Docker copies the owner of
 # the image's directory into a new, empty volume; without the directory the
 # volume is root's and uv cannot write to it. (The base image creates
 # ~/.cache but not ~/.cache/uv; once it does, this line can go.)
 && install -d -o builder -g builder /home/builder/.cache/uv

USER builder
