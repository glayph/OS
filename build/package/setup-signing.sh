#!/usr/bin/env bash
# Run ONCE on your own PC. Creates the key that signs Meow OS updates: the private half goes into the
# repository's Actions secret, the public half into the repository. Needs gpg and a logged-in gh.
set -euo pipefail
cd "$(dirname "$0")/../.."
pub=build/package/meowos-archive.asc
[[ ! -e $pub ]] || { echo "$pub already exists; replacing the key would cut off installed PCs." >&2; exit 1; }
gh auth status >/dev/null
GNUPGHOME=$(mktemp -d); export GNUPGHOME; trap 'rm -rf "$GNUPGHOME"' EXIT
gpg --batch --passphrase '' --quick-generate-key 'Meow OS updates' rsa4096 sign never
backup=$HOME/meowos-signing-key-PRIVATE.asc
(umask 077; gpg --armor --export-secret-keys >"$backup")
gh secret set MEOWOS_SIGNING_KEY <"$backup"
gpg --armor --export >"$pub"
git add "$pub"
git commit -m "Updates: add the public signing key"
git push
echo "Done. Keep $backup offline (a USB stick), then delete it from this PC."
