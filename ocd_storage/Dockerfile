FROM docker.io/chrislusf/seaweedfs:4.51
COPY entrypoint.sh /ocd-entrypoint.sh
RUN chmod +x /ocd-entrypoint.sh
EXPOSE 8333
ENTRYPOINT ["/ocd-entrypoint.sh"]
