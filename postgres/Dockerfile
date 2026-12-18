FROM python:3.14.10-slim AS certificates
FROM postgres:18.6 AS builder
COPY --from=certificates /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
RUN perl -pi -e 's{http://}{https://}g' /etc/apt/sources.list.d/debian.sources /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends build-essential postgresql-server-dev-18 ca-certificates curl
WORKDIR /extension
RUN curl -fsSL https://github.com/ibrahimkarimeddin/postgres-extensions-pg_ttl/archive/75a3e9afc647b98be1e5cd604dfa86d68ca874bd.tar.gz -o source.tar.gz \
    && printf '%s  source.tar.gz\n' '836203e7d4f8423f823ce56cd3a0df44e1c636e8012f5fceaa1902838144fbae' | sha256sum -c - \
    && tar -xzf source.tar.gz --strip-components=1 \
    && make && make install
FROM postgres:18.6
COPY --from=builder /usr/lib/postgresql/18/lib/pg_ttl_index.so /usr/lib/postgresql/18/lib/
COPY --from=builder /usr/share/postgresql/18/extension/pg_ttl_index* /usr/share/postgresql/18/extension/
CMD ["postgres", "-c", "shared_preload_libraries=pg_ttl_index", "-c", "pg_ttl_index.naptime=3600"]
