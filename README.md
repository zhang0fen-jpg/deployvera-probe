# deployvera-probe

Tiny always-on probe for testing free container hosting (DeployVera Container Free).
Stdlib-only Python HTTP service. Endpoints: `/info`, `/ping`, `/persist`, `/targets`.

`/persist` writes `data/probe-state.json` inside the container and returns the
previous state, so redeploy/restart persistence can be verified from outside.
