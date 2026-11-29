#!/bin/sh
set -e
: "${EJABBERD_MACRO_HOST:?}" "${EJABBERD_MACRO_MUC_HOST:?}"
tls=/opt/ejabberd/database/tls
if [ ! -s "$tls/server.pem" ]; then
  mkdir -p "$tls"
  openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=$EJABBERD_MACRO_HOST" \
    -addext "subjectAltName=DNS:$EJABBERD_MACRO_HOST,DNS:$EJABBERD_MACRO_MUC_HOST" \
    -keyout "$tls/server.key" -out "$tls/server.crt" 2>/dev/null
  cat "$tls/server.crt" "$tls/server.key" > "$tls/server.pem"
  rm "$tls/server.key"
  chmod 600 "$tls/server.pem"
  chmod 644 "$tls/server.crt"
fi
case "${XMPP_LOCAL_FRIENDS_ONLY:-true}" in
  true) ;;
  false) export EJABBERD_MACRO_LOCAL_FRIENDS_ONLY=false EJABBERD_MACRO_ALLOW_LOCAL_STRANGERS=true EJABBERD_MACRO_ROSTER_ACCESS=all ;;
  *) echo "XMPP_LOCAL_FRIENDS_ONLY must be true or false" >&2; exit 1 ;;
esac
case "${XMPP_ARCHIVE:-off}" in
  sql) export EJABBERD_CONFIG_PATH=/opt/xmpp/archive.yml ;;
  off) ;;
  *) echo "XMPP_ARCHIVE must be sql or off" >&2; exit 1 ;;
esac
exec ejabberdctl "$@"
