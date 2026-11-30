# Nextcloud

Nextcloud uses Postgres and Redis. Its external NAS storage is a local Nextcloud
mount backed by the host's `/mnt/nas` CIFS mount, exposed as `/data` in the
containers. Windows accesses the NAS directly over SMB; Nextcloud adds web,
database, file-cache and potentially preview processing. APCu and Redis caches
are already configured.

## Background jobs and logs

The `cron` service uses the same image, configuration and NAS mount as the web
service. It runs Nextcloud's cron script every five minutes. The background-job
mode and log level are stored in Nextcloud's persistent configuration: they are
currently `cron` and `2` (Warning), respectively.

From this directory, check the services and job state with:

```sh
docker compose ps
docker compose exec -u www-data nextcloud php occ config:app:get core backgroundjobs_mode
docker compose exec -u www-data nextcloud php occ config:app:get core lastcron
docker compose exec -u www-data nextcloud php occ background-job:running
docker compose exec -u www-data nextcloud php occ background-job:history -l 20
docker compose exec -u www-data nextcloud php occ config:system:get loglevel
```

`lastcron` is a Unix timestamp for a completed cron invocation; it does not
mean every individual job has completed. Job output and logs may contain private
file paths or other sensitive information.

On 2026-11-27, a manually initiated cron invocation started a `ScanFiles` job
that completed successfully after about 2 h 9 min. Other cron invocations
completed during that time. The scan was observed waiting on I/O during one
check. Check the running jobs before initiating another scan; do not interrupt
a scan solely because it is long-running.

Debug logging previously produced a roughly 4.2 GiB log. Nextcloud rotated it
to `/data/nextcloud/code/data/nextcloud.log.1`; lowering the log level does not
remove that file. Keep logs private and obtain approval before removing them.

## File browsing investigation

Measurements on 2026-11-27 were limited samples, not a Windows benchmark:

| Test | Result |
| --- | --- |
| First observed authenticated WebDAV listing of a directory with 1,564 entries | 1.68 s |
| Repeated WebDAV listings of that directory, before the logging and cron changes | 202–268 ms |
| Repeated WebDAV listings afterwards | 220–308 ms |
| Direct listing and metadata reads of the same NAS directory from the server | 223–354 ms |

The large test directory was a hidden thumbnail directory, not necessarily
representative of normal browsing. The direct NAS and WebDAV tests measure
different operations, and neither measures Windows Explorer. The measurements
do not establish a performance improvement from the configuration changes.

In another directory, two observed preview requests were served in at most
2 ms with a warm browser cache. This is not a comprehensive preview benchmark;
previews remain enabled. NAS change detection also remains enabled so changes
made outside Nextcloud can be discovered. Disabling it would require a reliable
reindexing strategy.

If browsing is slow again, identify a specific directory and compare first and
repeated visits on the affected device, locally and remotely if relevant. Use
browser network timings to distinguish the file-listing request, previews and
page rendering, and compare the same directory through Windows. Check running
background jobs and NAS health before changing preview or scan settings.
