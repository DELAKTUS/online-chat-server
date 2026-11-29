# API Coverage — ejabberd mod_http_api (26.09.1)

> Full coverage by default. Opt-outs are explicit, reasoned decisions. The backend reaches the admin API only from the compose network (plan 02 api_permissions allow-list); every INTEGRATE row is a method of `XmppClient` (plan 05) or the plan 02 probe.

| capability | decision | reason |
|---|---|---|
| add_rosteritem | INTEGRATE | |
| delete_rosteritem | INTEGRATE | |
| process_rosteritems (action list) | INTEGRATE | |
| process_rosteritems (action delete) | OPT-OUT | leaves the mod_roster cache stale (RESEARCH Pitfall 4); delete_rosteritem is used instead |
| get_roster | OPT-OUT | hides pending-only items (Pitfall 4); process_rosteritems list covers every read |
| kick_user | INTEGRATE | |
| unregister | INTEGRATE | |
| register, change_password, check_account, check_password (over HTTP) | OPT-OUT | explicitly out of scope: D-01 external auth makes the web app the only account and password store; no Jabber-side accounts (D-05) |
| create_room_with_opts | INTEGRATE | |
| destroy_room | INTEGRATE | |
| change_room_option | INTEGRATE | |
| get_room_options | INTEGRATE | |
| set_room_affiliation | INTEGRATE | |
| get_room_affiliations | INTEGRATE | |
| muc_online_rooms | INTEGRATE | |
| send_direct_invitation, subscribe_room, get_room_occupants, get_room_history | OPT-OUT | not needed: moderation stays on the web (D-27) and room histories stay separate (D-25) |
| status | INTEGRATE | |
| connected_users_info, connected_users_number | OPT-OUT | explicitly out of scope: connection dashboard is Phase 10 (XMPP-08) |
| incoming_s2s_number, outgoing_s2s_number | OPT-OUT | explicitly out of scope: federation and its statistics are Phase 10 (XMPP-05, XMPP-08, XMPP-09) |
| send_message, send_stanza, send_stanza_c2s | OPT-OUT | explicitly out of scope: web-to-Jabber messages belong to the Phase 10 bridge (XMPP-11); D-25 keeps histories separate |
| get_offline_count, delete_old_messages | OPT-OUT | not needed: offline storage stays stock (D-31) and account deletion clears it through unregister (D-15) |
| remove_mam_for_user, delete_old_mam_messages | OPT-OUT | not needed yet: mod_mam is off in Phase 9 (D-30); Phase 10 adds remove_mam_for_user to the deletion cleanup |
| set_vcard, get_vcard | OPT-OUT | not needed: no profile data is synced to Jabber |
| srg_create and other shared roster group commands | OPT-OUT | explicitly rejected: per-user rosters are written from friendships (D-11) |
| privacy_set and other privacy and block list commands | OPT-OUT | not needed: clients keep the stock XEP-0191 block list (D-30); the server-side rule is the roster filter (D-18) |
| registered_users, registered_vhosts, stats | OPT-OUT | not needed in Phase 9; any statistics screen is Phase 10 |
| oauth_issue_token and other OAuth commands | OPT-OUT | explicitly out of scope: X-OAUTH2 is disabled so only PLAIN is offered (D-01, Pitfall 11) |
| pubsub, http_upload, push and mqtt commands | OPT-OUT | explicitly out of scope: those modules are removed (D-30, REQUIREMENTS Out of Scope) |
| reload_config, restart, backup, mnesia and other node administration commands | OPT-OUT | not needed: the node is operated by compose and the console only; exposing them over HTTP would widen the admin surface |
