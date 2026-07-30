FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends binutils gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin runner

COPY --chmod=0555 run-capped /usr/local/bin/run-capped

USER 10001:10001
WORKDIR /tmp
