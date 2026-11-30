const { DatabaseSync, backup } = require('node:sqlite');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

async function main() {
  const dir = '/home/node/.n8n';
  const temp = path.join(dir, `.backup-${crypto.randomUUID()}.sqlite`);
  const destination = path.join(dir, 'database.backup.sqlite');
  let source;
  try {
    fs.closeSync(fs.openSync(temp, 'wx', 0o600));
    source = new DatabaseSync(path.join(dir, 'database.sqlite'), { readOnly: true });
    await backup(source, temp);
    const copy = new DatabaseSync(temp, { readOnly: true });
    try {
      if (copy.prepare('PRAGMA integrity_check').get().integrity_check !== 'ok') {
        throw new Error('SQLite backup integrity check failed');
      }
    } finally {
      copy.close();
    }
    fs.renameSync(temp, destination);
  } finally {
    if (source) source.close();
    if (fs.existsSync(temp)) fs.unlinkSync(temp);
  }
}

main().catch((error) => {
  console.error('n8n SQLite backup failed:', error.message);
  process.exitCode = 1;
});
