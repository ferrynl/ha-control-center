FROM python:3.13-alpine AS base
WORKDIR /app
COPY control_center /app/control_center
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
FROM base AS smart-worker
RUN apk add --no-cache smartmontools
ENTRYPOINT ["python", "-m", "control_center.smart_worker"]

FROM base AS web
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
EXPOSE 8099
CMD ["python", "-m", "control_center.server"]
