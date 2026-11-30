# n8n

n8n provides the workflow editor at `https://n8n.thomega.fr/`. Traefik uses
Authentik forward-auth restricted to `admin`; n8n also requires its own owner
account. Native OIDC requires a paid n8n plan. No host port or Docker socket is
exposed. n8n diagnostics, version notifications, remote templates and
unverified community packages are disabled.

Persistent state, SQLite and the generated credential-encryption key live under
`/data/n8n`. Before each local Restic backup, `backup-sqlite.cjs` uses SQLite's
online backup API, checks its integrity and atomically replaces
`database.backup.sqlite`. The live SQLite database and WAL files are excluded.
Failure to create the copy aborts the local backup; n8n must be running. Restic
also backs up the n8n configuration file with its encryption key: restore both
the database copy and configuration. An SQLite restore copy and its account
table were checked, but a full n8n restore with encrypted credentials has not yet
been tested.

## Setup

The owner account has been created through the Authentik-protected editor.
Store the password privately. The editor is not single sign-on: the owner
account is separate from Authentik.

All current n8n routes, including webhook and form URLs, are behind Authentik.
External webhooks are not configured or validated; do not bypass Authentik
without a separate, narrowly scoped design with authentication and replay
protection.
