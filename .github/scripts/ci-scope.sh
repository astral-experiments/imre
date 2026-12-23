#!/usr/bin/env bash
set -euo pipefail

thinlto=false
# False only for a pull request that changes nothing but prose.
code=true
if [[ "$GITHUB_EVENT_NAME" == pull_request ]]; then
  # The first parent of the PR merge commit is the base we are testing against.
  # Include both sides of renames, even when a change moves out of a watched path.
  git diff --no-renames --name-only -z HEAD^1 HEAD > "$RUNNER_TEMP/ci-paths"
  code=false
  while IFS= read -r -d '' path; do
    case "$path" in
      .github/workflows/ci.yml|.github/scripts/ci-scope.sh|.cargo/*|\
      Cargo.toml|Cargo.lock|crates/*/Cargo.toml|rust-toolchain.toml)
        RELEASE_ARTIFACTS=true
        FULL_ASAN=true
        thinlto=true ;;
      crates/*/build.rs|crates/imre-compiler/src/main.rs|crates/imre-compiler/src/cli.rs|\
      crates/imre-compiler/src/build_cache.rs|crates/imre-compiler/src/build_output.rs)
        RELEASE_ARTIFACTS=true
        thinlto=true ;;
      .github/workflows/*release*.yml|.github/scripts/select-macos-sdk.sh|\
      dist-workspace.toml|crates/*/dist.toml|pyproject.toml|uv.lock|scripts/release.sh|\
      scripts/bundle-linux-toolchain.py|scripts/prepare-shell-installer.py|\
      LICENSE-*|licenses/*|examples/conformance_report/upstream/LICENSE|crates/imre-runtime-jemalloc/*)
        RELEASE_ARTIFACTS=true ;;
      .github/scripts/ci-thinlto-ld.lld|tests/lto.py|tests/programs/short_strings.py|\
      tests/run_suites.py|tests/run_suites_children.py|tests/native.py|\
      tests/fixtures/module_values/*|tests/cases/module_values.py)
        thinlto=true ;;
    esac
    case "$path" in
      README.md|CHANGELOG.md|docs/*|benchmarks/*.md|tests/README.md) ;;
      *) code=true ;;
    esac
    case "$path" in
      tests/README.md) ;;
      crates/*|tests/*|stdlib/*)
        FULL_ASAN=true ;;
    esac
  done < "$RUNNER_TEMP/ci-paths"
elif [[ "$GITHUB_EVENT_NAME" == workflow_dispatch ]]; then
  thinlto=true
fi

echo "code=$code" >> "$GITHUB_OUTPUT"
echo "release_artifacts=$RELEASE_ARTIFACTS" >> "$GITHUB_OUTPUT"
echo "full_asan=$FULL_ASAN" >> "$GITHUB_OUTPUT"
echo "thinlto=$thinlto" >> "$GITHUB_OUTPUT"
