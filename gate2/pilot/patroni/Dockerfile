FROM postgres:16.4-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip python3-venv procps iproute2 \
 && python3 -m venv /opt/patroni && /opt/patroni/bin/pip install --no-cache-dir "patroni[etcd3]==3.3.2" "psycopg[binary]==3.2.3" \
 && rm -rf /var/lib/apt/lists/*
COPY patroni.yml.tmpl /etc/patroni.yml.tmpl
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && mkdir -p /var/lib/postgresql/data && chown -R postgres:postgres /var/lib/postgresql
USER postgres
ENTRYPOINT ["/entrypoint.sh"]
