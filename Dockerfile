FROM python:3.13-alpine AS base
RUN apk upgrade --no-cache \
    && (apk add --no-cache 'sqlite-libs>=3.54.1-r1' \
        || (printf '%s\n' '@sqlite-fix https://dl-cdn.alpinelinux.org/alpine/edge/main' >> /etc/apk/repositories \
            && apk add --no-cache 'sqlite-libs@sqlite-fix>=3.54.1-r1')) \
    && (apk add --no-cache 'busybox>=1.38.0-r12' 'busybox-binsh>=1.38.0-r12' 'ssl_client>=1.38.0-r12' \
        || (printf '%s\n' '@busybox-fix https://dl-cdn.alpinelinux.org/alpine/edge/main' >> /etc/apk/repositories \
            && apk add --no-cache 'busybox@busybox-fix>=1.38.0-r12' \
                'busybox-binsh@busybox-fix>=1.38.0-r12' 'ssl_client@busybox-fix>=1.38.0-r12')) \
    && python -m pip uninstall --root-user-action=ignore -y pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip
WORKDIR /app
COPY control_center /app/control_center
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
FROM base AS smart-worker
RUN apk add --no-cache smartmontools
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.smart_worker"]

FROM base AS database-worker
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.app_database_worker"]

FROM base AS docker-worker
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.docker_worker"]

FROM ghcr.io/aquasecurity/trivy@sha256:c5dcba0b33e1bb3fcd39976ee50c4266a6732b66debb824cfc135706d3a725df AS trivy-upstream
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
ARG CC_VERSION=1.0.0-rc.1
ARG CC_HASS_ARCH
LABEL io.hass.version="${CC_VERSION}" io.hass.type="app" io.hass.arch="${CC_HASS_ARCH}" \
      org.opencontainers.image.source="https://github.com/ferrynl/ha-control-center"
RUN mkdir -p /data && install -d -m 0700 -o 10001 -g 10001 /data/control-center
USER 10001:10001
EXPOSE 8099
CMD ["python", "-m", "control_center.start"]
