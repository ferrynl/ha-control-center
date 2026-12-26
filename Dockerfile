# ARM64 Alpine mirrors lag the signed 3.25 BusyBox security backport.
FROM python:3.13-alpine AS busybox-backport
ARG TARGETARCH
ENV ABUILD_USERDIR=/build/abuild-keys
RUN mkdir /patched \
    && if [ "$TARGETARCH" = "arm64" ]; then \
        apk add --no-cache alpine-sdk curl \
        && curl -fsSL https://codeload.github.com/alpinelinux/aports/tar.gz/4d62dac8d4f41291a4424ce7bc29773a53d72336 -o /tmp/aports.tar.gz \
        && echo 'b8ca50e5710ec01a9fa0086fc61bce0c2893ee9b02f3466d515a29b63a5c55d9  /tmp/aports.tar.gz' | sha256sum -c - \
        && mkdir -p /build/main \
        && tar -xzf /tmp/aports.tar.gz -C /build/main --strip-components=2 \
            aports-4d62dac8d4f41291a4424ce7bc29773a53d72336/main/busybox \
        && cd /build/main/busybox \
        && abuild-keygen -an \
        && cp /build/abuild-keys/*.rsa.pub /etc/apk/keys/ \
        && apk update \
        && apk add --no-cache --virtual .busybox-build-deps perl linux-headers "openssl-dev>3" zip \
        && SUDO_APK=apk REPODEST=/packages abuild -Fr \
        && mkdir /patched/keys \
        && cp /build/abuild-keys/*.rsa.pub /patched/keys/ \
        && find /packages -type f \( -name busybox-1.38.0-r13.apk \
            -o -name busybox-binsh-1.38.0-r13.apk -o -name ssl_client-1.38.0-r13.apk \) \
            -exec cp '{}' /patched/ ';'; \
    fi

FROM python:3.13-alpine AS base
RUN --mount=from=busybox-backport,source=/patched,target=/patched,ro apk upgrade --no-cache \
    && (apk add --no-cache 'sqlite-libs>=3.54.1-r1' \
        || (printf '%s\n' '@sqlite-fix https://dl-cdn.alpinelinux.org/alpine/edge/main' >> /etc/apk/repositories \
            && apk add --no-cache 'sqlite-libs@sqlite-fix>=3.54.1-r1')) \
    && if [ -d /patched/keys ]; then \
        set -- /patched/keys/*.rsa.pub \
        && cp "$1" /etc/apk/keys/ \
        && apk add --no-cache /patched/busybox-1.38.0-r13.apk \
            /patched/busybox-binsh-1.38.0-r13.apk /patched/ssl_client-1.38.0-r13.apk \
        && rm "/etc/apk/keys/${1##*/}"; \
       else \
        apk add --no-cache 'busybox>=1.38.0-r12' 'busybox-binsh>=1.38.0-r12' 'ssl_client>=1.38.0-r12'; \
       fi \
    && python -m pip uninstall --root-user-action=ignore -y pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip
WORKDIR /app
COPY control_center /app/control_center
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
FROM base AS smart-worker
RUN apk add --no-cache smartmontools
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.smart_worker"]

# Supervisor grants hardware access only to this optional companion.
FROM smart-worker AS smart-worker-haos
ARG CC_VERSION
ARG CC_HASS_ARCH
LABEL io.hass.version="${CC_VERSION}" io.hass.type="app" io.hass.arch="${CC_HASS_ARCH}" \
      org.opencontainers.image.source="https://github.com/ferrynl/ha-control-center"
USER 0:0
CMD ["--output", "/share/control-center-smart/smart.json"]

FROM base AS database-worker
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.app_database_worker"]

# Root reads metadata in other apps' read-only configuration directories.
FROM database-worker AS database-worker-haos
ARG CC_VERSION
ARG CC_HASS_ARCH
LABEL io.hass.version="${CC_VERSION}" io.hass.type="app" io.hass.arch="${CC_HASS_ARCH}" \
      org.opencontainers.image.source="https://github.com/ferrynl/ha-control-center"
USER 0:0
CMD ["--root", "/addon_configs", "--output", "/share/control-center-database/database.json"]

# The isolated companion uses NET_RAW for header-only IP accounting.
FROM base AS traffic-worker
ARG CC_VERSION
ARG CC_HASS_ARCH
LABEL io.hass.version="${CC_VERSION}" io.hass.type="app" io.hass.arch="${CC_HASS_ARCH}" \
      org.opencontainers.image.source="https://github.com/ferrynl/ha-control-center"
USER 0:0
ENTRYPOINT ["python", "-m", "control_center.peer_traffic_worker"]

FROM base AS docker-worker
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.docker_worker"]

FROM ghcr.io/aquasecurity/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36 AS trivy-upstream
FROM base AS cve-worker
ENV TRIVY_CACHE_DIR=/tmp/trivy-cache
COPY --from=trivy-upstream /usr/local/bin/trivy /usr/local/bin/trivy
RUN trivy --version
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.cve_worker"]

FROM python:3.13-alpine AS zyxel-runtime
RUN python -m pip install --no-cache-dir --target /zyxel-runtime \
    "nr7101 @ https://codeload.github.com/zulufoxtrot/nr7101/tar.gz/7a697e4ca08fa99089316305f3aba8547edd957f#sha256=0e3514fa013d35d4126760dd86c144364afad4a1d7f0bb3741d727c1cc67ab52" \
    "requests>=2.34.2,<3" "urllib3>=2.8.0,<3" "pycryptodome>=3.23,<4"

FROM base AS web
COPY --from=zyxel-runtime /zyxel-runtime /usr/local/lib/python3.13/site-packages
ARG CC_VERSION=1.0.11-beta.1
ARG CC_HASS_ARCH
LABEL io.hass.version="${CC_VERSION}" io.hass.type="app" io.hass.arch="${CC_HASS_ARCH}" \
      org.opencontainers.image.source="https://github.com/ferrynl/ha-control-center"
RUN mkdir -p /data && install -d -m 0700 -o 10001 -g 10001 /data/control-center
USER 10001:10001
EXPOSE 8099
CMD ["python", "-m", "control_center.start"]
