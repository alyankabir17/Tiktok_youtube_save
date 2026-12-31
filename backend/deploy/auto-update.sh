#!/usr/bin/env bash
# Runs on the server every two minutes (videosave-update.timer). Installs the newest commit on
# main once its tests pass on GitHub, and goes back to the previous version if it doesn't start.
set -euo pipefail

ROOT=${ROOT:-/opt/videosave}
GITHUB_REPO=${GITHUB_REPO:-alyankabir17/Tiktok_youtube_save}
HEALTH_TRIES=${HEALTH_TRIES:-60}
export COMPOSE_PROJECT_NAME=videosave

test_result() { # success, failure, or pending when the tests haven't finished
  curl -fsS -m 20 "https://api.github.com/repos/$GITHUB_REPO/commits/$1/check-runs?check_name=backend-tests" |
    python3 -c '
import json, sys
runs = json.load(sys.stdin)["check_runs"]
done = runs and runs[0]["status"] == "completed"
print(("success" if runs[0]["conclusion"] == "success" else "failure") if done else "pending")'
}

start() { # checkout must already be at the wanted commit
  APP_COMMIT=$(git rev-parse --short HEAD) docker compose -f backend/docker-compose.yml up -d --no-build --remove-orphans
  for _ in $(seq "$HEALTH_TRIES"); do
    docker compose -f backend/docker-compose.yml exec -T api curl -fsS -m 5 http://127.0.0.1:8000/api/health >/dev/null 2>&1 && return 0
    sleep 2
  done
  return 1
}

main() { # a function, so this file can be replaced while it runs
  exec 9>"$ROOT/update.lock"
  flock -n 9 || exit 0
  cd "$ROOT/repo"
  git fetch -q origin main
  new=$(git rev-parse origin/main)
  current=$(cat "$ROOT/deployed")
  [ "$new" = "$current" ] && exit 0
  [ "$new" = "$(cat "$ROOT/broken" 2>/dev/null || true)" ] && exit 0

  if git diff --quiet "$current" "$new" -- backend; then # only the website or docs changed
    echo "$new" >"$ROOT/deployed"
    exit 0
  fi

  result=$(test_result "$new")
  if [ "$result" != success ]; then
    echo "${new:0:7}: tests $result, staying on ${current:0:7}"
    exit 0
  fi

  echo "${new:0:7}: tests passed, installing"
  docker tag videosave-api:latest videosave-api:previous
  git reset -q --hard "$new"
  if docker compose -f backend/docker-compose.yml build -q api && start; then
    echo "$new" >"$ROOT/deployed"
    docker image prune -f >/dev/null
    docker builder prune -f --filter until=168h >/dev/null
    echo "${new:0:7}: running"
  else
    echo "${new:0:7}: did not start, going back to ${current:0:7}"
    docker compose -f backend/docker-compose.yml logs --tail 30 api || true
    echo "$new" >"$ROOT/broken"
    git reset -q --hard "$current"
    docker tag videosave-api:previous videosave-api:latest
    start || echo "The previous version did not start either"
    exit 1
  fi
}

main "$@"
