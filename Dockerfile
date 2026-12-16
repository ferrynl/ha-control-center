FROM python:3.13-alpine AS base
RUN apk upgrade --no-cache \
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

FROM aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36 AS trivy-upstream
FROM base AS cve-worker
ENV TRIVY_CACHE_DIR=/tmp/trivy-cache
COPY --from=trivy-upstream /usr/local/bin/trivy /usr/local/bin/trivy
RUN trivy --version
USER 10001:10001
ENTRYPOINT ["python", "-m", "control_center.cve_worker"]

FROM base AS web
ARG CC_VERSION=0.2.0-beta.20
ARG CC_HASS_ARCH
LABEL io.hass.version="${CC_VERSION}" io.hass.type="app" io.hass.arch="${CC_HASS_ARCH}" \
      org.opencontainers.image.source="https://github.com/ferrynl/ha-control-center"
RUN mkdir -p /data && install -d -m 0700 -o 10001 -g 10001 /data/control-center
USER 10001:10001
EXPOSE 8099
CMD ["python", "-m", "control_center.start"]
