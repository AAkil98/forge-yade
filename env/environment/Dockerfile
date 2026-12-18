# The environment image (ENV-1): everything runs and exhibit builds need,
# and none of forge's own code, which is mounted from the repo (ENV-2).
# Built for linux/amd64 and linux/arm64 from this one file (ENV-3).

FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

# Every Ubuntu package comes from the archive as it was at this moment.
ARG SNAPSHOT=20261217T000000Z
ENV DEBIAN_FRONTEND=noninteractive

# The snapshot service is HTTPS-only, and the base image has no CA
# certificates. So the first step installs them with the TLS peer check
# skipped. apt still checks every index against Ubuntu's signing key, so
# nothing unsigned can get in. Every later step uses normal TLS.
#
# The snapshot server is slow and sometimes answers 503, so apt retries each
# download, and downloaded packages are kept in a BuildKit cache outside the
# image: a failed build's next attempt fetches only what's missing. Ubuntu's
# docker-clean setting, which deletes them after each install, is removed.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean \
 && echo "APT::Snapshot \"${SNAPSHOT}\";" > /etc/apt/apt.conf.d/50snapshot \
 && echo 'Acquire::Retries "10";' > /etc/apt/apt.conf.d/50retries \
 && apt-get -o Acquire::https::Verify-Peer=false update \
 && apt-get -o Acquire::https::Verify-Peer=false install -y --no-install-recommends ca-certificates \
 && apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends yade git python3-pip \
 && rm -rf /var/lib/apt/lists/*

# Python packages beyond Ubuntu's, pinned with hashes (ENV-1). They go in
# their own folder, on PYTHONPATH, so YADE's Python sees them too (ARCH-9).
COPY requirements.lock check_no_overlap.py /tmp/env/
RUN python3 -m pip install --no-cache-dir --no-deps --require-hashes \
      --only-binary=:all: --break-system-packages \
      --target /opt/forge/site -r /tmp/env/requirements.lock \
 && python3 /tmp/env/check_no_overlap.py /opt/forge/site \
      /usr/lib/python3/dist-packages /usr/local/lib/python3.14/dist-packages \
 && rm -rf /tmp/env
ENV PYTHONPATH=/opt/forge/site

# The marker file forge checks before it runs anything (REPRO-1).
RUN mkdir -p /etc/forge-yade \
 && echo "snapshot ${SNAPSHOT}" > /etc/forge-yade/environment
