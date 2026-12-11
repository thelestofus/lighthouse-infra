# Host metrics

Prometheus on vm04 scrapes the five private addresses over mutually authenticated HTTPS every 15 seconds. The Linux service runs as a dynamic unprivileged user with a 128 MiB memory limit and a 20% quota of one CPU. It reads CPU, memory, filesystem, block device and network interface counters. The dashboard compares the five machines with one color per machine. Disk rates count whole devices, and network rates use the primary Azure interface, eth0.

## Provision or renew

1. Copy the files in this directory to a root-owned directory on each approved host. Verify its hostname, Azure identity, private IP, available port 9100, and the SSH host key before installation.
2. Run `sudo ./cert request vm01` on vm01 and use the matching host name on each other VM. On vm04 also run `sudo ./cert request prometheus`. The output is a public certificate request. Private keys stay on their source machine.
3. On vm04 pipe each verified request into `sudo ./cert sign NAME`, using the corresponding VM name or `prometheus`. The signing authority lives under `/etc/lighthouse-node-metrics-ca`. Copy only its public `ca.crt` and the signed server certificate to the originating host under `/etc/lighthouse-node-metrics/{ca.crt,server.crt}`. Put the signed client certificate and public CA under `/etc/lighthouse-node-metrics-client/{client.crt,ca.crt}` on vm04. Keep these directories root-owned with mode 0700 and their files at 0600. Leaf certificates last 365 days. Repeat these steps before expiration.
4. Run `sudo ./install PRIVATE_IP` on each target. On vm04 pass the actual private platform Docker network name as the second argument. The installer verifies the release checksum and server certificate. Only vm04 and, on vm04 itself, the platform bridge subnet can reach the listener. Every scrape also requires the dedicated client certificate.
5. On vm04 create or identify the platform Prometheus volume, then run `sudo ./install-client VOLUME PINNED_PROMETHEUS_IMAGE` before starting or reloading Prometheus with the node job. Use the existing volume and image from the running stack when updating it. The helper populates `/prometheus/node-metrics-tls` as the Prometheus service user. Protect backups of this volume as credentials.
6. Validate the candidate configuration with the stack's `promtool check config`. Preserve the inode of the live single-file bind mount when installing an update, send Prometheus SIGHUP, and check its reload timestamp and success metric. Verify `up{job="node"}` is 1 on all five targets. After at least two samples, check the six dashboard queries. A scrape without a client certificate must fail.

## Rollback

Restore the previous Prometheus configuration and reload it before disabling the target units with `sudo systemctl disable --now lighthouse-node-exporter.service`. Restore the previous dashboard revision. Recorded samples follow the platform's existing retention. Retain the protected signing material for an approved reinstall or renewal.
