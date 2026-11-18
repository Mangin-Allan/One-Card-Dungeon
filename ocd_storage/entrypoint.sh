#!/bin/sh
# Démarre SeaweedFS avec une API S3 sur le port 8333.
# La clé d'accès vient des variables d'environnement, pas de l'image.
set -e

: "${S3_ACCESS_KEY:?S3_ACCESS_KEY manquante}"
: "${S3_SECRET_KEY:?S3_SECRET_KEY manquante}"

mkdir -p /data/seaweedfs /etc/seaweedfs
cat > /etc/seaweedfs/s3.json <<JSON
{
  "identities": [
    {
      "name": "ocd-api",
      "credentials": [{ "accessKey": "${S3_ACCESS_KEY}", "secretKey": "${S3_SECRET_KEY}" }],
      "actions": ["Admin", "Read", "Write", "List", "Tagging"]
    }
  ]
}
JSON

exec weed server \
  -dir=/data/seaweedfs \
  -ip.bind=0.0.0.0 \
  -master.telemetry=false \
  -master.volumeSizeLimitMB=100 \
  -s3 \
  -s3.port=8333 \
  -s3.config=/etc/seaweedfs/s3.json
