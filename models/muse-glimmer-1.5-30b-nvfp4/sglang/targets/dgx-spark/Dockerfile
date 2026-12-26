# Requires the local ARM64 runtime prepared in RUN-0004.
FROM dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels

COPY --chmod=0755 start.sh /opt/dgxspark/start.sh
ENTRYPOINT ["/opt/dgxspark/start.sh"]
