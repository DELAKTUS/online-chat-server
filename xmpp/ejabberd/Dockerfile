FROM ghcr.io/processone/ejabberd:26.09.1
USER root
RUN apk add --no-cache python3 openssl
COPY compile.sh mod_local_friends_only.erl /tmp/build/
RUN sh /tmp/build/compile.sh /tmp/build/mod_local_friends_only.erl /opt/ejabberd-26.09/lib/ejabberd-26.9.0/ebin && rm -r /tmp/build
COPY extauth.py /opt/xmpp/extauth.py
COPY ejabberd.yml /opt/xmpp/ejabberd.yml
COPY --chmod=755 entrypoint.sh /opt/xmpp/entrypoint.sh
ENV EJABBERD_CONFIG_PATH=/opt/xmpp/ejabberd.yml
USER ejabberd
ENTRYPOINT ["/sbin/tini", "--", "/opt/xmpp/entrypoint.sh"]
CMD ["foreground"]
