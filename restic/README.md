# Backup schedule

All times use `Europe/Paris`.

| Job | Schedule | Snapshot tag | Sources |
| --- | --- | --- | --- |
| Local | Every two hours | `homelab` | `BACKUP_PATHS`: `/data` and the existing Compose project directories |
| Home Assistant | With the 02:00 local job | `homelab` | Automatic HA backup, then database dumps and local files |
| NAS files | Daily at 02:00 | `homelab-nas` | `NAS_BACKUP_PATHS`: `/mnt/nas-images` and `/mnt/nas/Documents` |
| Off-site copy | After the Monday/Thursday NAS job | Both tags | Copy both snapshot groups to the existing Pi repository |

NAS changes now have **daily**, not two-hourly, recovery points. Local databases
are still dumped before every local backup. NAS-only jobs do not dump databases.
No new bind mounts or container restart are needed for this split.

## Concurrency and retention

Local and NAS jobs use separate nonblocking locks, so a long NAS walk does not
skip the next local backup. Duplicate jobs in the same group still fail with
"Another backup is already running".

Repository maintenance takes the other group's lock before `forget --prune`.
If the other backup is active, maintenance is explicitly deferred to a later
run instead of conflicting with it. Normal backup creation can run concurrently.
Keep `--ignore-inode`, `--no-scan` and `--group-by host,tags`.

Both groups retain the existing rules: hourly snapshots within 24 hours, seven
daily, four weekly and twelve monthly. `--group-by host,tags` keeps their
retention and automatic parents independent. Copy and off-site retention select
both tags using separate `--tag` arguments.

## Initial NAS parent

On 2026-11-27, the existing full snapshot `bddcbcc4` was filtered with
`restic rewrite --include` into a NAS-only seed, then that new snapshot was
retagged `homelab-nas`. The original full snapshot was preserved. No `--forget`
or `--new-time` option was used.

Seed `9393c480` retains the original 14:00 backup time. Its tree contains
178,443 NAS files and no local filesystem entries. This is an existing recovery
point, not a newly executed daily backup. Restic's actual parent selection was
verified against it without scanning NAS file contents.

If a repository has no `homelab-nas` snapshot, the first `--nas` job requires
`NAS_INITIAL_PARENT`: an existing full snapshot containing both NAS paths.
It passes that ID via `--parent`; missing configuration or failed snapshot lookup
aborts rather than silently rereading the entire NAS. Later jobs select their
own NAS parent automatically.

## Dashboard and alerts

- `nas.json`: local `homelab` snapshots stored in the NAS repository; existing
  "NAS" card and three-hour alert.
- `nas-files.json`: daily `homelab-nas` snapshots; "NAS files" card and approved
  30-hour alert, allowing six hours beyond the daily interval.
- `rpi.json`: both groups after a successful off-site copy; existing 100-hour
  alert.

Snapshot lists and repository metrics use unique temporary files so concurrent
jobs cannot overwrite each other's in-progress output.

## Manual use and validation

```sh
# Local backup, then copy all existing local and NAS snapshots.
docker exec restic /home/thome/homelab-compose/restic/backup.sh --push

# Fresh NAS backup, then copy both snapshot groups.
docker exec restic /home/thome/homelab-compose/restic/backup.sh --nas --push

# Focused tests with mocked Docker/restic; no production data or Pi access.
docker run --rm --network none --entrypoint bash \
  --mount type=bind,src="$PWD/restic",dst=/work,readonly \
  homelab-restic:0.19.1 -c \
  'bash /work/test-backup-modes.sh && bash /work/test-dump-mariadb.sh'
```

Manual commands include repository maintenance and/or Pi access: obtain approval
before running them. Never combine `--nas` with `--ha`.

Deployment validation passed mode/parent/copy/retention tests, an overlapping
NAS/local test, and the existing MariaDB failure tests. A real local dry run
selected 429,898 files and no NAS paths. The split cron is installed in the
running container and persisted in Compose; unrelated cron entries were retained.
Only homepage was restarted, with approval. Live validation observed the local
run at 2026-11-30 00:00 complete in 4m39s and the NAS run at 2026-11-29 02:00
complete in about 25m10s with snapshot `82f75df1`; the separate 02:00 local
backup also completed, with no skipped run. The next off-site copy is scheduled
for 2026-12-03 at 02:00.
