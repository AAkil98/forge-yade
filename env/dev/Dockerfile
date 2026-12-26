# The dev image (QUAL-4): the environment image plus the test and code-check
# tools. Tests run here; study runs and exhibit builds never do (REPRO-1).
# Build context: env/ (so the build can reuse environment/check_no_overlap.py).

# The environment image. CI always passes its digest (ghcr.io/...@sha256:...);
# the default is the local tag that env/README.md's build command gives it.
ARG ENVIRONMENT=forge-yade-environment:dev
FROM ${ENVIRONMENT}

ARG TARGETARCH

# ShellCheck for the forge entry script (QUAL-6), and VTK's Python package,
# with which the tests read snapshots back (APP-26, decision 0033). Both come
# from the environment's snapshot: its apt settings are inherited. So this VTK
# is the one that YADE loads.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    apt-get update \
 && apt-get install -y --no-install-recommends python3-vtk9 shellcheck \
 && rm -rf /var/lib/apt/lists/*

# gitleaks for the secrets check (QUAL-7). Ubuntu's is from 2023, so this is
# the upstream release, checked against the SHA-256 its release published.
ARG GITLEAKS_VERSION=8.30.1
ARG GITLEAKS_SHA256_AMD64=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
ARG GITLEAKS_SHA256_ARM64=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080
RUN case "${TARGETARCH}" in \
      amd64) arch=x64;   sum="${GITLEAKS_SHA256_AMD64}" ;; \
      arm64) arch=arm64; sum="${GITLEAKS_SHA256_ARM64}" ;; \
      *) echo "unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
 && file="gitleaks_${GITLEAKS_VERSION}_linux_${arch}.tar.gz" \
 && python3 -I -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' \
      "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/${file}" "/tmp/${file}" \
 && echo "${sum}  /tmp/${file}" | sha256sum -c - \
 && tar -xzf "/tmp/${file}" -C /usr/local/bin gitleaks \
 && rm "/tmp/${file}"

# Python tools in their own virtual environment, which sees the image's
# packages and must not replace any of them (QUAL-4). The lock leaves out
# every package the environment image has (dev/environment.txt).
COPY dev/requirements.lock environment/check_no_overlap.py /tmp/dev/
RUN python3 -m venv --system-site-packages --without-pip /opt/forge/tools \
 && python3 -m pip --python /opt/forge/tools/bin/python install \
      --no-cache-dir --no-deps --require-hashes --only-binary=:all: \
      -r /tmp/dev/requirements.lock \
 && python3 /tmp/dev/check_no_overlap.py /opt/forge/tools/lib/python3.14/site-packages \
      /usr/lib/python3/dist-packages /opt/forge/site \
 && rm -rf /tmp/dev
ENV PATH=/opt/forge/tools/bin:${PATH}

# The marker file forge checks to refuse runs and exhibit builds (REPRO-1).
RUN echo "dev image" > /etc/forge-yade/dev
