# Hermes Agent

Hermes runs behind Traefik with Authentik OIDC and uses a local model through
an internal proxy. Separate read-only gateways expose Home Assistant and Google
APIs; credentials and persistent application data stay outside the repository.

## Configuration

1. Copy `.env.dist` to `.env` and set the Authentik client settings.
2. Copy `docker-compose.yml.dist` to `docker-compose.yml` and
   `model-proxy.conf.dist` to `model-proxy.conf`.
3. Replace `<LOCAL_AI_SUBNET>` and `<LOCAL_AI_BRIDGE_GATEWAY>` with the
   private Docker subnet and its gateway. Use the same gateway in both files.
   The host's model tunnel and Home Assistant must be reachable at the
   configured ports.
4. Provision the gateway credential files at the paths specified in the Compose
   file, with restricted permissions. Never commit credentials or tokens.

The local Compose and proxy configuration files are ignored by Git because
they contain private network settings. The gateway requires `HA_BASE_URL` and
`HA_TOKEN_FILE` in its environment. Refer to the local-only
`.private/README.md` for deployment-specific plans and validation.
