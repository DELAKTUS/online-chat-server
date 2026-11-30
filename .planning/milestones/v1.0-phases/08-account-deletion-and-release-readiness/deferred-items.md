## Deferred Items

- Simultaneous mass reconnect closes sockets with 1013
  status: acknowledged
  **What:** 300 users arriving at once each trigger a `presence.changed` to all 300 sockets of the 1000-member room, about 300 frames per socket against the 256-frame `Connection.queue`; found by the plan 08-07 capacity check when its sockets were opened at once. Arrivals at 10 per second pass.
