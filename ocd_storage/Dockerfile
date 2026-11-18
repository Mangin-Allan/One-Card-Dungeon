FROM docker.io/chrislusf/seaweedfs:4.51
EXPOSE 8333
ENTRYPOINT ["weed"]
CMD ["server", "-dir=/data", "-ip.bind=0.0.0.0", "-master.telemetry=false", "-master.volumeSizeLimitMB=100", "-s3", "-s3.port=8333"]
