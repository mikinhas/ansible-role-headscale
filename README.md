# ansible-role-headscale

Ansible role to deploy [Headscale](https://github.com/juanfont/headscale) via Docker.

## Requirements

- Docker installed and running on the target host, with the Docker SDK for
  Python (installed however you like, the role does not manage it)
- `community.docker` Ansible collection

## Dependencies

None.

## Role Variables

### General

| Variable | Default | Description |
|---|---|---|
| `headscale_version` | `v0.29` | Headscale Docker image tag |
| `headscale_domain` | `headscale.example.com` | Public domain for the Headscale server |
| `headscale_server_url` | `https://{{ headscale_domain }}` | URL the clients use to reach Headscale |
| `headscale_data_dir` | `/opt/headscale` | Data directory on the host |
| `headscale_user` | `root` | Owner of the files and directories created on the host |
| `headscale_group` | `root` | Group of the files and directories created on the host |
| `headscale_container_name` | `headscale` | Docker container name |
| `headscale_image` | `headscale/headscale:{{ headscale_version }}` | Full Docker image reference |
| `headscale_docker_networks` | `[]` | Docker networks created and attached to the container (list of `{name: ...}`), empty means the default bridge |
| `headscale_published_ports` | `[]` | Host ports published for the container |
| `headscale_extra_volumes` | `[]` | Extra volumes mounted in the container, e.g. to provide TLS certificates |

### Server

| Variable | Default | Description |
|---|---|---|
| `headscale_listen_addr` | `0.0.0.0:8080` | HTTP listen address |
| `headscale_metrics_listen_addr` | `0.0.0.0:9090` | Metrics endpoint listen address |
| `headscale_grpc_listen_addr` | `0.0.0.0:50443` | gRPC listen address |

### TLS

By default the role expects TLS to be terminated in front of Headscale, e.g. by
a reverse proxy forwarding to port 8080. Setting either a certificate pair or
the Let's Encrypt hostname makes Headscale serve HTTPS itself on
`headscale_listen_addr`; publish that port (and port 80 for the HTTP-01
challenge) with `headscale_published_ports`.

| Variable | Default | Description |
|---|---|---|
| `headscale_tls_cert_path` | `""` | Certificate path inside the container, mount it with `headscale_extra_volumes` |
| `headscale_tls_key_path` | `""` | Private key path inside the container |
| `headscale_tls_letsencrypt_hostname` | `""` | Hostname for the built-in Let's Encrypt client |
| `headscale_tls_letsencrypt_challenge_type` | `HTTP-01` | ACME challenge type (`HTTP-01` or `TLS-ALPN-01`) |
| `headscale_tls_letsencrypt_listen` | `:http` | Listen address for the HTTP-01 challenge |

### Database

Headscale is deployed with SQLite, the only database the role configures.

| Variable | Default | Description |
|---|---|---|
| `headscale_database_path` | `/var/lib/headscale/db.sqlite` | Path to the SQLite database (inside the container) |

### DERP

| Variable | Default | Description |
|---|---|---|
| `headscale_derp_urls` | `["https://controlplane.tailscale.com/derpmap/default"]` | DERP map URLs |
| `headscale_derp_auto_update` | `true` | Enable automatic DERP map updates |
| `headscale_derp_update_frequency` | `24h` | DERP map update frequency |

### DNS

| Variable | Default | Description |
|---|---|---|
| `headscale_dns_base_domain` | `tailnet.internal` | Base domain for MagicDNS |
| `headscale_dns_magic_dns` | `true` | Enable MagicDNS |
| `headscale_dns_nameservers_global` | `["1.1.1.1", "1.0.0.1"]` | Global DNS nameservers |
| `headscale_dns_extra_records` | `[]` | Extra DNS records, list of dicts with `name`, `type` and `value` |

### IP Prefixes

| Variable | Default | Description |
|---|---|---|
| `headscale_prefixes_v4` | `100.64.0.0/10` | IPv4 prefix for the tailnet |
| `headscale_prefixes_v6` | `fd7a:115c:a1e0::/48` | IPv6 prefix for the tailnet |

### Users

| Variable | Default | Description |
|---|---|---|
| `headscale_users` | `[]` | Tailnet users. Each entry takes `name`, optional `preauthkey` (default `false`), `expiration` (default `24h`), `approve_routes` (list of CIDRs) and `exit_node` (bool) |
| `headscale_preauthkeys_dir` | `{{ headscale_data_dir }}/preauthkeys` | Where generated pre-auth keys are stored on the host |
| `headscale_preauthkeys_regenerate` | `[]` | Names of users whose pre-auth key is created again even though its file exists. A key is otherwise only created when the file is missing, so pass this when the stored key has expired or was used, e.g. `-e '{"headscale_preauthkeys_regenerate": ["alice"]}'` |

### Policy

`headscale_policy` is the single switch: when `true` the role renders
`policy.json`, points `policy.path` at it and restarts headscale; when `false`
the file is removed and headscale runs with no policy at all. The content is
driven by the variables below — empty sections are left out of the file.

Route and exit node approvals live here rather than on the clients: a node
advertising `192.168.1.0/24` is approved on registration if its user appears in
`autoApprovers.routes`, so nothing has to be approved by hand after a reinstall.

| Variable | Default | Description |
|---|---|---|
| `headscale_policy` | `false` | Render and load the policy file |
| `headscale_policy_acls` | `[]` | ACL rules. Empty renders one open rule from the configured prefixes to themselves, every auto-approved route and `autogroup:internet` when exit nodes are approved (since 0.29 `*` only covers `100.64.0.0/10` and the ULA range). Your own rules replace it |
| `headscale_policy_groups` | `{}` | Groups, e.g. `{"group:admins": ["alice@"]}` |
| `headscale_policy_tag_owners` | `{}` | Tag owners, e.g. `{"tag:server": ["group:admins"]}` |
| `headscale_policy_hosts` | `{}` | Host aliases, e.g. `{"home-lan": "192.168.1.0/24"}` |
| `headscale_policy_ssh` | `[]` | Tailscale SSH rules |
| `headscale_policy_auto_approvers_routes` | `{}` | Extra route approvers, merged with the users' `approve_routes` |
| `headscale_policy_auto_approvers_exit_node` | `[]` | Extra exit node approvers, merged with the users having `exit_node: true` |

```yaml
headscale_policy: true
headscale_users:
  - name: home
    preauthkey: true
    approve_routes:
      - "192.168.1.0/24"
  - name: laptop
    preauthkey: true
```

## Example Playbook

```yaml
- hosts: headscale
  roles:
    - role: mikinhas.headscale
      vars:
        headscale_version: "v0.29"
        headscale_domain: "hs.example.com"
```

Without a reverse proxy, with a certificate obtained by Headscale itself:

```yaml
- hosts: headscale
  roles:
    - role: mikinhas.headscale
      vars:
        headscale_domain: "hs.example.com"
        headscale_listen_addr: "0.0.0.0:443"
        headscale_tls_letsencrypt_hostname: "hs.example.com"
        headscale_published_ports:
          - "80:80"
          - "443:443"
```

## License

MIT

## Author

Michael MACHADO
