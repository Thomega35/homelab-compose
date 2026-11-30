# homelab-compose

Simple Docker Compose files for my homelab services.

## Services

- `authentik/`: Identity provider and forward-auth middleware for Traefik
- `beeper/`: Self-hosted Beeper Bridge Manager for WhatsApp and Instagram
- `bentopdf/`: BentoPDF client-side PDF toolbox behind Traefik + Authentik
- `dawarich/`: Dawarich location history (Postgres/PostGIS, Redis) with Authentik OIDC login
- `excalidash/`: Excalidash Excalidraw dashboard (frontend + backend) with Authentik OIDC login
- `genealogy/`: Gramps Web (multi-tree) with Authentik OIDC login
- `grafana/`: Observability stack (Grafana, Prometheus, Loki, Alloy, Node Exporter)
- `homeassistant/`: Home Assistant, Mosquitto and Zigbee2MQTT
- `homepage/`: Custom homepage on `thomega.fr` (service status, server/NAS/Pi storage with Immich & backup share, Minecraft & Palworld overview) behind Authentik
- `immich-app/`: Immich stack (server, ML, Redis, Postgres) and Immich Kiosk
- `lan-orangutan/`: LAN Orangutan network device scanner (host network)
- `local-ai/`: Hermes Agent with a local Windows model, behind Traefik + Authentik
- `meshcentral/`: MeshCentral remote device management
- `minecraft/`: Minecraft server with the BlueMap web map
- `n8n/`: Workflow automation behind Traefik + Authentik ([setup and backup notes](n8n/README.md))
- `book-stack/`: BookStack with native Authentik OIDC and MariaDB ([backup and recovery tests](book-stack/README.md))
- `nextcloud/`: Nextcloud with Postgres and Redis, data on the NAS ([operations and browsing investigation](nextcloud/README.md))
- `obsidian/`: Obsidian desktop app in the browser (Selkies), vaults in `/data/obsidian/config`, behind Traefik + Authentik
- `openspeedtest/`: OpenSpeedTest self-hosted speed test server
- `palworld/`: Palworld dedicated server with a Discord whitelist bot
- `pihole/`: Pi-hole DNS (macvlan), not the LAN default: the ISP box does DHCP and DNS, currently under maintenance
- `portainer/`: Portainer CE container management UI
- `qdirstat/`: QDirStat disk usage analyzer (host `/` mounted read-only) behind Traefik + Authentik
- `restic/`: Local backups every 2 h (Postgres and BookStack MariaDB dumps, `/data`), NAS files daily, and copy of both groups to the Pi's WD My Cloud twice a week ([schedule](restic/README.md))
- `rpi/`: Raspberry Pi stacks (see [rpi/README.md](rpi/README.md))
- `rustdesk/`: RustDesk self-hosted server (hbbs + hbbr)
- `screeps/`: Screeps relay UI behind Traefik + Authentik
- `super-productivity/`: Super Productivity + WebDAV sync behind Traefik
- `thelounge/`: The Lounge web IRC client behind Traefik + Authentik (private mode: own account, persistent connection)
- `traefik/`: Reverse proxy + TLS (Let's Encrypt DNS challenge with Cloudflare) + Cloudflare DDNS
- `uptime-kuma/`: Uptime Kuma monitoring dashboard
- `vscode/`: code-server exposed behind Traefik + Authentik
- `wud/`: What's Up Docker image update checks behind Traefik + Authentik

## Dependency graph

```mermaid
graph LR
    Internet((Internet)) -->|80/443| Traefik
    CF[Cloudflare DNS / ACME] <-->|DDNS + DNS challenge| Traefik

    subgraph Edge
        Traefik
        Authentik
        AKDB[(authentik Postgres)]
        Authentik --> AKDB
    end

    Traefik -.->|docker.sock labels| Docker{{Docker socket}}

    subgraph ForwardAuth["Authentik forward-auth (Traefik middleware)"]
        Homepage
        TraefikDash[Traefik dashboard]
        Prometheus
        Kiosk[Immich Kiosk]
        Zigbee2mqtt[Zigbee2MQTT]
        Qdirstat[QDirStat]
        Vscode[code-server]
        Screeps[Screeps]
        SuperProd[Super Productivity]
        UptimeKuma[Uptime Kuma]
        WUD
        Bentopdf[BentoPDF]
        LanOrangutan[LAN Orangutan]
        Pihole[Pi-hole]
        TheLounge[The Lounge]
        Obsidian
        N8n[n8n]
    end

    subgraph OIDC["Authentik OAuth2 / OIDC (app login)"]
        Grafana
        Immich
        Nextcloud
        HomeAssistant[Home Assistant]
        Portainer
        Dawarich
        Excalidash
        Meshcentral[MeshCentral]
        Genealogy[Gramps Web]
        BookStack[BookStack]
        Hermes[Hermes Agent]
    end

    subgraph Public["Traefik only (no Authentik)"]
        Openspeedtest[OpenSpeedTest]
        BlueMap
    end

    Traefik --> ForwardAuth
    Traefik --> OIDC
    Traefik --> Public
    ForwardAuth -->|forward-auth| Authentik
    OIDC -->|OAuth2 / OIDC| Authentik

    subgraph Observability
        Loki
        Alloy
        NodeExp[Node Exporter]
        Cadvisor[cAdvisor]
    end

    Grafana --> Prometheus
    Grafana --> Loki
    Alloy -->|push logs| Loki
    Prometheus -->|scrape| NodeExp
    Prometheus -->|scrape over Tailscale| RpiNodeExp[Pi Node Exporter]
    Prometheus -->|scrape| Cadvisor
    Prometheus -->|scrape| Traefik
    Prometheus -->|scrape| Authentik
    Prometheus -->|scrape| Dawarich
    Prometheus -->|scrape| Grafana

    subgraph Data["Per-app data services"]
        ImmichDB[(Immich Postgres + Redis)]
        ImmichML[Immich ML]
        DawarichDB[(Dawarich DB)]
        NextcloudDB[(Nextcloud Postgres + Redis)]
        GrampsRedis[(Gramps Redis)]
        ExcaliBack[Excalidash backend]
    end

    Immich --> ImmichDB
    Immich --> ImmichML
    Kiosk --> Immich
    Zigbee2mqtt -->|MQTT| HomeAssistant
    Dawarich --> DawarichDB
    Nextcloud --> NextcloudDB
    Genealogy --> GrampsRedis
    Excalidash --> ExcaliBack

    subgraph Games["Game servers"]
        Palworld
        PalBot[Palworld whitelist bot]
        PalProxy[Palworld docker-proxy]
        Minecraft
    end

    BlueMap -.->|served by| Minecraft
    PalBot --> Palworld
    PalBot --> PalProxy
    PalProxy -.-> Docker

    Homepage -->|PROMETHEUS_URL| Prometheus
    Homepage -->|LOKI_URL| Loki
    Homepage -->|REST API| Palworld
    Homepage -->|status ping| Minecraft
    Homepage --> HPProxy[Homepage docker-proxy]
    HPProxy -.-> Docker

    Restic -->|Postgres and BookStack MariaDB dumps + volume backup| Docker
    Restic -->|Immich / repo sizes, textfile| NodeExp
    UptimeKuma -.->|monitors| ForwardAuth
    UptimeKuma -.->|monitors| OIDC
    WUD -.->|image updates| Docker
    Portainer -.-> Docker

    Rustdesk[RustDesk hbbs] --> Hbbr[RustDesk hbbr]
    BeeperBridge[Beeper WhatsApp and Instagram bridges] -->|outbound websocket| Internet
    Hermes --> ModelProxy[Hermes model proxy]
    ModelProxy -->|private SSH tunnel| WindowsModel[llama.cpp on Windows]
```

## Authentication

Every web app goes through Traefik. Authentik (`auth.thomega.fr`) protects them in one of two ways:

| Mode | Apps |
| --- | --- |
| **Forward-auth** (Traefik `authentik-auth@docker` middleware + Authentik proxy provider, login before the app loads) | Homepage, Traefik dashboard, Prometheus, Immich Kiosk, Zigbee2MQTT, BentoPDF, Screeps, Super Productivity, Uptime Kuma, What's Up Docker, Pi-hole (`/admin/img` + `/api` bypass), LAN Orangutan, QDirStat, VS Code, The Lounge, Obsidian, n8n |
| **OAuth2 / OIDC** (Authentik OAuth2 provider, "Login with Authentik" in the app) | Grafana, Immich, Nextcloud, Home Assistant, Portainer, Dawarich, Excalidash, MeshCentral, Gramps Web, BookStack, Hermes |
| **None** (public) | OpenSpeedTest, BlueMap (Minecraft map) |

Not web apps: RustDesk, Minecraft, Palworld, Restic, Beeper bridges. The Pi services (`rpi/`) are LAN-only.

Most OIDC clients are configured in each app's UI (Immich, Nextcloud, Home Assistant, Portainer). The `.env`-based clients are Grafana, Dawarich, Excalidash, BookStack, Gramps Web, and Hermes; MeshCentral uses `config.json`.




## Requirements

- Docker + Docker Compose v2
- Valid `.env` values for each stack that needs secrets/tokens

## Quick start

1. Go to a stack folder (`authentik`, `grafana`, `homeassistant`...).
2. Create required `.env` if the stack provides a template.
3. Start the stack.
4. Open its URL.

Commands:

```bash
cd <stack-folder>
[ -f .env.dist ] && cp .env.dist .env
docker compose up -d
docker compose ps
docker compose logs -f
```

## URLs

- Homepage: `https://thomega.fr`
- Hermes Agent: `https://hermes.thomega.fr`
- n8n: `https://n8n.thomega.fr`
- BentoPDF: `https://pdf.thomega.fr`
- BlueMap (Minecraft map): `https://minecraft.thomega.fr`
- Dawarich: `https://dawa.thomega.fr`
- Excalidash: `https://excalidash.thomega.fr`
- Gramps Web: `https://gen.thomega.fr`
- Grafana: `https://grafana.thomega.fr`
- Prometheus: `https://prometheus.thomega.fr`
- Home Assistant: `https://home.thomega.fr`
- Immich: `https://photo.thomega.fr`
- Immich Kiosk: `https://kiosk.thomega.fr`
- LAN Orangutan: `https://lano.thomega.fr`
- Nextcloud: `https://nextcloud.thomega.fr`
- Obsidian: `https://obsidian.thomega.fr`
- OpenSpeedTest: `https://speed.thomega.fr`
- Portainer: `https://portainer.thomega.fr`
- QDirStat: `https://qdirstat.thomega.fr`
- RustDesk server: `https://rust.thomega.fr`
- Screeps: `https://screeps.thomega.fr`
- Super Productivity: `https://sp.thomega.fr`
- The Lounge (IRC): `https://irc.thomega.fr`
- Traefik dashboard: `https://traefik.thomega.fr`
- Authentik: `https://auth.thomega.fr`
- MeshCentral: `https://mesh.thomega.fr`
- BookStack: `https://oscp.thomega.fr`
- Pi-hole: `https://hole.thomega.fr`
- Uptime Kuma: `https://upk.thomega.fr`
- VS Code: `https://vscode.thomega.fr`
- What's Up Docker: `https://wud.thomega.fr`
- Zigbee2MQTT: `https://zigbee2mqtt.thomega.fr`

## Notes

- `traefik/` creates the shared Docker network `traefik-net`; start this stack before other services that attach to it.
- `homepage/` also joins `grafana_monitoring` (Loki) and `palworld_default` (Palworld REST API): start `grafana/` and `palworld/` first. Services and game settings are in `homepage/config.yml`.
- `pihole/` uses macvlan with a static IP (`PIHOLE_IP`) and wildcard DNS for `*.thomega.fr` routed to the server (`SERVER_IP`); set them in `pihole/.env`. It is not the LAN DNS/DHCP server anymore (repeated outages, probably from the macvlan network): the ISP box handles both.
- `nextcloud/` runs background jobs every five minutes in the `cron` service, sharing the app's configuration and NAS mount. Nextcloud's background job mode is set to Cron and its log level to Warning in the persistent app configuration; check them with `docker compose exec -u www-data nextcloud php occ config:app:get core backgroundjobs_mode` and `docker compose exec -u www-data nextcloud php occ config:system:get loglevel`. The external NAS storage keeps change detection enabled so Windows changes can be discovered.

## Host: VS Code remote access from the CLI

When the host has no graphical desktop, the standalone VS Code CLI can share this repository through a secure tunnel. The `code` command may instead resolve to VS Code Server's file-opening CLI, which does not support tunnels. Install the standalone CLI as the normal user who owns the workspace (not as `root`):

```bash
mkdir -p "$HOME/.local/share/vscode-cli"
cd "$HOME/.local/share/vscode-cli"
curl -L --fail 'https://update.code.visualstudio.com/latest/cli-linux-x64/stable' \
  -o vscode_cli.tar.gz
tar -xzf vscode_cli.tar.gz
```

Start the tunnel from the repository root:

```bash
cd <repository-path>
umask 077
mkdir -p "$HOME/.cache/vscode-tunnel"
"$HOME/.local/share/vscode-cli/code" tunnel --accept-server-license-terms --name homelab-compose \
  > "$HOME/.cache/vscode-tunnel/homelab-compose.log" 2>&1
```

The tunnel command stays running. In another terminal, follow its sign-in instructions. When prompted, open <https://github.com/login/device> and enter the one-time code shown in the host terminal. Never add that code to this README or share it:

```bash
tail -f "$HOME/.cache/vscode-tunnel/homelab-compose.log"
```

Complete the requested account sign-in, then open [vscode.dev/agents](https://vscode.dev/agents) and connect to `homelab-compose`. Authenticate in the browser with the account authorized for the tunnel. Keep the tunnel process running while using the remote workspace. Check its state with `"$HOME/.local/share/vscode-cli/code" tunnel status`; stop the tunnel with Ctrl+C in the terminal running it. This is separate from the `vscode/` code-server web app listed above.

## Host: NAS mounts before Docker

The NAS shares `/mnt/nas` (restic repository, Nextcloud data) and `/mnt/nas-images` (Immich uploads) are CIFS mounts in the host `/etc/fstab` (`_netdev`). NetworkManager can report the network online at boot before the LAN interface has an address. The mounts then fail with `cifs_mount failed w/return code = -101` (network unreachable) and Docker starts with empty mountpoints:

- `restic` exits with code 127: `open /mnt/nas/backups: no such file or directory`.
- `immich_server` restarts in a loop: `Failed to read ... encoded-video/.immich`.

A `docker.service` drop-in retries the mounts for up to 60 s before Docker starts. If the NAS is still unreachable, Docker starts anyway so the other apps keep working.

`/etc/systemd/system/docker.service.d/wait-nas.conf`:

```ini
# NetworkManager reports online before the LAN has an address, so the boot CIFS mounts can fail.
[Service]
ExecStartPre=-/usr/local/sbin/wait-nas-mounts.sh
```

`/usr/local/sbin/wait-nas-mounts.sh` (mode `0755`):

```sh
#!/bin/sh
# Retry the NAS CIFS mounts before Docker starts, so containers don't bind-mount empty mountpoints.
for i in $(seq 1 12); do
    ok=1
    for m in /mnt/nas /mnt/nas-images; do
        mountpoint -q "$m" || mount "$m" 2>/dev/null || ok=0
    done
    [ "$ok" = 1 ] && exit 0
    sleep 5
done
echo "NAS mounts still missing, starting Docker anyway" >&2
exit 0
```

Apply with `sudo systemctl daemon-reload`; check with `systemctl cat docker.service`. The script's output is in `journalctl -b -u docker`.

If the shares are still missing after boot (NAS down at the time), mount them and restart the containers that use them:

```bash
sudo systemctl start mnt-nas.mount 'mnt-nas\x2dimages.mount'
docker restart restic immich_server
cd nextcloud && docker compose restart
```
