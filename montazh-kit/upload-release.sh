#!/bin/zsh
# Usage: upload-release.sh <tag> "<title>" file1 [file2 ...]
# Uploads heavy files (.mp4, main .blend) to a release in 0zoyberg/zoyberg-works.
# Asset name = <parent folder>-<file name>, so film.mp4 from two works never collide.
set -e
tag=$1; title=$2; shift 2
cd ~/zoyberg-work
tmp=$(mktemp -d)
for f in "$@"; do
  top=${f%%/*}; base=${f:t}
  cp -c "$f" "$tmp/$top-$base"   # APFS clone, takes no extra space
done
gh release view "$tag" >/dev/null 2>&1 || gh release create "$tag" --title "$title" --notes "Final video and Blender file. Prompt, scripts and logs are in the folders of the same name."
gh release upload "$tag" "$tmp"/* --clobber
rm -rf "$tmp"
