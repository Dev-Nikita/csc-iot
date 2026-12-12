#!/bin/bash
set -e
sed "s/__NAME__/${PATRONI_NAME}/g" /etc/patroni.yml.tmpl > /tmp/patroni.yml
exec /opt/patroni/bin/patroni /tmp/patroni.yml
