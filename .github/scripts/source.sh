#!/usr/bin/env bash
set -euo pipefail

# Resolve once. Fetch the selected object only if a build is required.
if [[ $1 == resolve ]]; then
  tags=$(git ls-remote --tags --refs "$UPSTREAM_REPO")
  latest=$(awk -F/ '$3 ~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && NF == 3 {print $3}' <<<"$tags" | sort -V | tail -1)
  [[ -n $latest ]] || { echo "No stable upstream version found" >&2; exit 1; }
  ref=${INPUT_REF:-$latest}
  [[ $ref =~ ^[a-zA-Z0-9_][a-zA-Z0-9_./-]{0,118}$ ]] || { echo "Invalid ref" >&2; exit 1; }
  git check-ref-format "refs/heads/$ref"
  revision=$(awk -v tag="refs/tags/$ref" '$2 == tag {print $1}' <<<"$tags")
  release=
  promote=false
  if [[ -n $revision && $ref =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    tag=$ref
    release=$ref
    if [[ $ref == "$latest" ]]; then promote=true; fi
  else
    # Keep branch names and commits out of the release tag namespace.
    tag="ref-${ref//\//-}"
  fi
  {
    echo "ref=$ref"
    echo "revision=$revision"
    echo "tag=$tag"
    echo "release=$release"
    echo "promote=$promote"
  } >> "$GITHUB_OUTPUT"
  echo "Upstream $ref -> $tag (promote=$promote)"
  exit 0
fi

repo=$(mktemp -d)
git init -q "$repo"
git -C "$repo" remote add origin "$UPSTREAM_REPO"
if git -C "$repo" fetch -q --depth=1 origin "${REVISION:-$USQUE_REF}"; then
  commit=$(git -C "$repo" rev-parse 'FETCH_HEAD^{commit}')
else
  # Git servers require a full object id for a shallow fetch.
  [[ -z $REVISION && $USQUE_REF =~ ^[0-9a-fA-F]{7,39}$ ]] || exit 1
  git -C "$repo" fetch -q origin
  commit=$(git -C "$repo" rev-parse --verify "$USQUE_REF^{commit}")
fi
mkdir "$SOURCE_DIR"
git -C "$repo" archive "$commit" | tar -x -C "$SOURCE_DIR"
git -C "$repo" log -1 --format='%h %cI' "$commit" > "$SOURCE_DIR/.usque-revision"
go_version=$(awk '$1 == "go" {print $2; exit}' "$SOURCE_DIR/go.mod")
[[ $go_version =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]] || exit 1
echo "go_version=$go_version" >> "$GITHUB_OUTPUT"
echo "Building $commit with Go $go_version"
