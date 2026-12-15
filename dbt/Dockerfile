# dbt's official image has no Apple Silicon (arm64) build, so we make our own.
FROM python:3.12-slim

RUN pip install --no-cache-dir dbt-core==1.8.9 dbt-postgres==1.8.2

WORKDIR /usr/app
ENTRYPOINT ["dbt"]
CMD ["build", "--profiles-dir", "."]
