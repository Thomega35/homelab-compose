#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/bin" "$work/metrics" "$work/dumps"
cp "$script_dir/backup.sh" "$work/"
cat > "$work/.env" <<EOF
BACKUP_PATHS=$work/dumps
NAS_BACKUP_PATHS="/mnt/nas-images /mnt/nas/Documents"
NAS_INITIAL_PARENT=full-parent
BOOKSTACK_DB_CONTAINER=test-db
DUMP_DIR=$work/dumps
METRICS_DIR=$work/metrics
SNAPSHOTS_DIR=$work/snapshots
N8N_SQLITE_BACKUP_SCRIPT=$work/n8n-backup.cjs
RESTIC_REPOSITORY=$work/repository
RESTIC_PASSWORD_FILE=$work/password
RPI_REPOSITORY=sftp:test@invalid.example:/backups
EOF
touch "$work/n8n-backup.cjs"
cat > "$work/dump-mariadb.sh" <<'EOF'
printf 'dump\n' >> "$DUMPS_LOG"
printf 'SQL\n' > "$2"
EOF
cat > "$work/bin/docker" <<'EOF'
#!/usr/bin/env bash
if [[ "$1" == ps ]]; then exit 0; fi
if [[ "$1" == exec && "$2" == -i && "$3" == n8n ]]; then
  printf 'n8n\n' >> "$DUMPS_LOG"
  [[ "${N8N_FAIL:-0}" == 0 ]]
  exit
fi
if [[ "$1" == exec ]]; then printf '0\n'; exit 0; fi
exit 1
EOF
cat > "$work/bin/restic" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$*" >> "$RESTIC_LOG"
case " $* " in
  *" backup "*)
    if [[ "${HOLD_NAS:-0}" == 1 && " $* " == *" --tag homelab-nas "* ]]; then
      touch "$TEST_WORK/nas-started"
      while [[ ! -f "$TEST_WORK/release-nas" ]]; do sleep 0.1; done
    fi
    ;;
  *" snapshots "*)
    if [[ "${SNAPSHOT_FAIL:-0}" == 1 ]]; then echo 'ERROR: snapshot lookup failed' >&2; exit 1; fi
    if [[ " $* " == *" --tag homelab-nas "* && "${NAS_EXISTS:-0}" == 1 ]]; then
      printf '[{"id":"nas-parent"}]\n'
    else
      printf '[]\n'
    fi
    ;;
  *" stats "*) printf '{"total_size":1}\n' ;;
esac
EOF
printf '#!/bin/sh\nexit 0\n' > "$work/bin/ssh-agent"
printf '#!/bin/sh\nexit 0\n' > "$work/bin/ssh-add"
chmod +x "$work/bin/"*
export PATH="$work/bin:$PATH" RESTIC_LOG="$work/restic.log" DUMPS_LOG="$work/dumps.log" TEST_WORK="$work"

bash "$work/backup.sh" > "$work/local.log"
grep -q "^backup --tag homelab .* $work/dumps$" "$RESTIC_LOG"
[[ "$(wc -l < "$DUMPS_LOG")" == 2 ]]
grep -qx n8n "$DUMPS_LOG"
echo 'PASS: local mode dumps databases and backs up local paths only'

: > "$RESTIC_LOG"
bash "$work/backup.sh" --nas --push > "$work/nas.log"
grep -q '^backup --tag homelab-nas --parent full-parent .* /mnt/nas-images /mnt/nas/Documents$' "$RESTIC_LOG"
grep -q ' copy --tag homelab --tag homelab-nas ' "$RESTIC_LOG"
grep -q ' forget --tag homelab --tag homelab-nas --group-by host,tags ' "$RESTIC_LOG"
[[ "$(wc -l < "$DUMPS_LOG")" == 2 ]]
echo 'PASS: first NAS mode seeds the parent, skips dumps, and copies/retains both tag groups'

: > "$RESTIC_LOG"
if ! NAS_EXISTS=1 bash "$work/backup.sh" --nas > "$work/nas-existing.log" 2>&1; then
  cat "$work/nas-existing.log" "$RESTIC_LOG"
  echo 'FAIL: existing NAS group backup failed' >&2
  exit 1
fi
grep -q '^backup --tag homelab-nas --ignore-inode' "$RESTIC_LOG"
if grep -q -- --parent "$RESTIC_LOG"; then echo 'FAIL: existing NAS group still uses initial parent' >&2; exit 1; fi
echo 'PASS: later NAS backups select their own grouped parent'

: > "$RESTIC_LOG"
if SNAPSHOT_FAIL=1 bash "$work/backup.sh" --nas > "$work/error.log" 2>&1; then exit 1; fi
if grep -q '^backup ' "$RESTIC_LOG"; then echo 'FAIL: snapshot lookup failure did not abort backup' >&2; exit 1; fi
if bash "$work/backup.sh" --nas --ha > "$work/error.log" 2>&1; then exit 1; fi
echo 'PASS: failed parent lookup and invalid NAS/HA combination abort'

: > "$RESTIC_LOG"
if N8N_FAIL=1 bash "$work/backup.sh" > "$work/n8n-error.log" 2>&1; then
  echo 'FAIL: n8n backup failure did not abort' >&2
  exit 1
fi
grep -q 'n8n SQLite backup failed; backup aborted' "$work/n8n-error.log"
if grep -q '^backup ' "$RESTIC_LOG"; then echo 'FAIL: restic ran after n8n backup failure' >&2; exit 1; fi
echo 'PASS: n8n backup failure aborts before restic'

: > "$RESTIC_LOG"
HOLD_NAS=1 bash "$work/backup.sh" --nas > "$work/overlap-nas.log" &
nas_pid=$!
for i in $(seq 1 100); do [[ ! -f "$work/nas-started" ]] || break; sleep 0.1; done
test -f "$work/nas-started"
bash "$work/backup.sh" > "$work/overlap-local.log"
grep -q 'Deferring forget/prune' "$work/overlap-local.log"
if grep -q '^forget ' "$RESTIC_LOG"; then echo 'FAIL: prune ran during the other backup' >&2; exit 1; fi
touch "$work/release-nas"
wait "$nas_pid"
echo 'PASS: a running NAS backup does not block local backups or allow concurrent prune'
