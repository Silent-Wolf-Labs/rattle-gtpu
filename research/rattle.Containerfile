# gtpu-rattle: builds the Rattle programs for the full experiment. Like the `consumer` image of swl-rattle's
# container/Containerfile, it has only gcc and Bazel. Rattle itself is mounted when it runs, from the swl-rattle package.
FROM docker.io/library/ubuntu:24.04
ENV LC_ALL=C.UTF-8 HOME=/root
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends ca-certificates curl gcc libc6-dev >/dev/null
RUN curl -fsSL --retry 4 -o /usr/local/bin/bazel https://github.com/bazelbuild/bazelisk/releases/download/v1.31.0/bazelisk-linux-amd64 \
    && echo "37c6c243a5a0d2cb6a16a74012c108c47ae9eb5c0455251881e66e7f393a4ce1  /usr/local/bin/bazel" | sha256sum --check - \
    && chmod 755 /usr/local/bin/bazel
# Bazelisk refuses a download of Bazel 9.3.1 with another checksum.
ENV USE_BAZEL_VERSION=9.3.1 BAZELISK_VERIFY_SHA256=7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c
