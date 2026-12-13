FROM python:3.13-alpine
WORKDIR /app
COPY control_center /app/control_center
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
EXPOSE 8099
CMD ["python", "-m", "control_center.server"]
