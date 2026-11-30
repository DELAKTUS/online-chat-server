# API Coverage — SMTP (aiosmtplib) and Mailpit

> Full coverage by default. Opt-outs are explicit, reasoned decisions.

The phase sends password-reset mail over SMTP (Mailpit by default, any SMTP server through the SMTP_* variables) and reads caught mail through Mailpit's HTTP API in the smoke script only. The Sessions, auth and users routes are this project's own API, not an external integration.

| capability | decision | reason |
|---|---|---|
| smtp.send-message | INTEGRATE | |
| smtp.auth-login | INTEGRATE | |
| smtp.starttls | INTEGRATE | |
| smtp.implicit-tls | INTEGRATE | |
| smtp.timeout | INTEGRATE | |
| smtp.multipart-text-html | INTEGRATE | |
| smtp.custom-tls-context | OPT-OUT | not needed: Mailpit needs no TLS and public SMTP providers use public CAs |
| smtp.smtputf8-addresses | OPT-OUT | not needed yet: no app code; aiosmtplib negotiates it when the server offers it, untested in this phase |
| smtp.vrfy-expn | OPT-OUT | not needed: the app never probes mailboxes |
| smtp.dsn-bounce-handling | OPT-OUT | not needed: a failed send is logged as a warning and the request still answers 202 |
| smtp.connection-pooling | OPT-OUT | not needed: reset mail volume is a few messages per user |
| smtp.xoauth2 | OPT-OUT | explicitly out of scope: OAuth is in the REQUIREMENTS Out of Scope table |
| mailpit.web-ui | INTEGRATE | |
| mailpit.api-list-messages | INTEGRATE | |
| mailpit.api-read-message | INTEGRATE | |
| mailpit.api-delete-search-tags | OPT-OUT | not needed: reviewers use the web UI; the smoke script uses unique addresses instead of clearing the inbox |
| mailpit.api-release-relay | OPT-OUT | not needed: real delivery goes through the SMTP_* variables, not Mailpit relay |
| mailpit.api-websocket-events | OPT-OUT | not needed by app code; nginx proxies the upgrade only so the Mailpit UI works |
