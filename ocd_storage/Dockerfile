FROM docker.io/chrislusf/seaweedfs:4.51
COPY master.toml /etc/seaweedfs/master.toml
EXPOSE 8333
ENTRYPOINT ["weed"]
# volumeSizeLimitMB=30 : petits volumes, le compactage a besoin de peu de place temporaire.
# garbageThreshold=0.1 : les sauvegardes réécrites (copie crash à chaque tour) sont récupérées plus tôt.
# volume.max=16 : au plus 16 x 30 Mo = 480 Mo de données, le disque ne se remplit plus.
CMD ["server", "-dir=/data", "-ip.bind=0.0.0.0", "-master.telemetry=false", "-master.volumeSizeLimitMB=30", "-master.garbageThreshold=0.1", "-volume.max=16", "-s3", "-s3.port=8333"]
