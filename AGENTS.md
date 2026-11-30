# AGENTS.md

Docker Compose stacks for a single homelab server (`thome-server`) plus a Raspberry Pi (`rpi/`). Overview of the services, auth modes and URLs: [README.md](README.md). This repo is public on GitHub.

## Never commit

- Secrets, tokens, passwords, IPs (LAN or Tailscale) or internal hostnames. Use placeholders such as `<RPI_TAILSCALE_IP>`.
- `.env`, `config.json`, `*/secrets/*` are ignored; each has a committed `.dist` template with placeholder values. Adding a variable or secret means updating the `.dist` too.
- Never print the content of a secret file in the terminal or chat; refer to it by path.
- `todo.md` is a local-only personal checklist, ignored by Git. Never force-add or commit it.
- Keep personal information and hosted-service content and plans in ignored `.private/` directories, not in public files; operational identifiers may remain public.

## Conventions

- One folder per stack with its `docker-compose.yml`; extra config files next to it. Persistent data lives in `/data/<stack>`, not in the repo.
- Web apps: on the external `traefik-net` network, `traefik.enable=true`, router on the `websecure` entrypoint, `Host(...)` on `thomega.fr` subdomains, `traefik.docker.network=traefik-net`. TLS and the wildcard Let's Encrypt certificate are set on the `websecure` entrypoint, so routers don't need `tls.certresolver`.
- Auth: prefer the app's own OAuth2/OIDC login with Authentik (`.env` client settings, `.env.dist` placeholders) whenever the app supports it. Otherwise put it behind the `authentik-auth@docker` forward-auth middleware, which needs an Authentik proxy provider (forward auth, single application) for the host, attached to the embedded outpost, and disable the app's own login when it can without losing features (single login through Authentik; The Lounge keeps its accounts, since its public mode drops the IRC connection and history when the tab closes). Public only on purpose.
- Before provisioning Authentik applications, consult the local operations guide for provider, icon and access-group requirements.
- Pin image versions (no `latest`). Update checks by What's Up Docker: use `wud.tag.include`/`wud.tag.exclude`/`wud.watch.digest` labels to match the image's tag scheme, `wud.watch=false` for locally built images.
- New or removed stack: update the README (service list, mermaid graph, authentication table, URLs) and the homepage `config.yml` service list.
- Comments explain why, in English. Commit messages: one imperative sentence describing the change.
- Do not add Copilot as a commit author, committer, or co-author.
- When the user teaches a new convention or a fix during a chat, add it to this file without being asked.

## Environment

- Confirm whether the session runs in the `vscode` container or on the host before assuming tool availability or restart impact.
- Leave the separate Compose projects outside this repository alone.

## Before acting

Ask first before: restarting or recreating a stack other than the one being edited, `docker compose down`, deleting volumes or `/data` content, `restic unlock`/`forget`/`prune` by hand, changes on the host outside Docker, anything on the Pi, `git push`.

Restarting `traefik` or `authentik` interrupts shared web access. Restarting `vscode` disconnects code-server editor/agent sessions, but not an independent host SSH session; do not automatically exclude its update when operating through SSH.

## Task-specific guidance

Before provisioning Authentik, upgrading images, or working on the host, restic, homepage, Uptime Kuma, BookStack or the Pi, read the relevant section of the local-only [operations guide](.private/operations.md). If it is unavailable, ask before acting rather than assuming local details. For hosted BookStack content, also read the local-only [.private/bookstack.md](.private/bookstack.md).

- Review release notes and back up before image upgrades; stop SQLite apps before copying their data.
- Authentik recreation risks shared access. Follow the operations guide's TCP database authentication checks; ask before password repair.
- Before editing the bind-mounted `restic/backup.sh`, check whether it is running; if so, replace it atomically, never edit it in place.
- The Pi has its own checkout with local edits; never overwrite them.
- Public service guidance: [restic](restic/README.md), [BookStack recovery](book-stack/README.md), [Uptime Kuma](uptime-kuma/README.md), [Raspberry Pi](rpi/README.md).
