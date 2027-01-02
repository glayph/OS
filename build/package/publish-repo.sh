#!/usr/bin/env bash
# Turn a folder of .deb files into a signed flat apt repository.
# Usage: publish-repo.sh FOLDER   (the signing key must already be in the gpg keyring)
# The folder is the "apt/" of the source line, so package paths are written as apt/<file>: the clean
# .../releases/download/apt/<file> addresses of the GitHub release named "apt".
set -euo pipefail
cd "${1:?usage: publish-repo.sh FOLDER}"
[[ ${PWD##*/} == apt ]] || { echo "the folder must be named apt" >&2; exit 1; }
(cd .. && apt-ftparchive packages apt) >Packages
gzip -9nkf Packages
rm -f Release InRelease Release.gpg
apt-ftparchive -o APT::FTPArchive::Release::Origin="Meow OS" -o APT::FTPArchive::Release::Codename=apt/ release . >../Release.meowos
mv ../Release.meowos Release
gpg --batch --yes --clearsign -o InRelease Release
gpg --batch --yes --armor --detach-sign -o Release.gpg Release
