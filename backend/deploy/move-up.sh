#!/usr/bin/env bash
# Runs every minute on the small server (videosave-move.timer). Creates Oracle's bigger free ARM
# server as soon as there is room, installs VideoSave on it, and passes all visitors on to it. The
# public address stays the same. If the bigger server stops answering, the small one takes over.
set -euo pipefail

ROOT=${ROOT:-/opt/videosave}
OCI=${OCI:-/opt/oci-cli/bin/oci}
NAME=videosave-big
TRY_EVERY=${TRY_EVERY:-300}
STATE=$ROOT/move
ROUTE=$ROOT/routes/big.caddy

say() { echo "$*"; }
oci_() { "$OCI" --auth instance_principal --no-retry --connection-timeout 10 --read-timeout 60 "$@"; }
get() { cat "$STATE/$1" 2>/dev/null || true; }
on_big() { ssh -i "$ROOT/move_key" -o BatchMode=yes -o ConnectTimeout=10 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$STATE/known_hosts" "ubuntu@$(get private_ip)" "$@"; }

find_server() {
  oci_ compute instance list --compartment-id "$COMPARTMENT" --display-name "$NAME" --all \
    --query "data[?\"lifecycle-state\"!='TERMINATED' && \"lifecycle-state\"!='TERMINATING'].id | [0]" --raw-output 2>/dev/null | grep '^ocid1' || true
}

create_server() {
  local now zone out found
  now=$(date +%s)
  [ $((now - $(get last_try || true) + 0)) -ge "$TRY_EVERY" ] || return 1
  echo "$now" >"$STATE/last_try"
  found=$(find_server)
  if [ -n "$found" ]; then echo "$found" >"$STATE/id"; return 0; fi
  for zone in $ZONES; do
    if out=$(oci_ compute instance launch --compartment-id "$COMPARTMENT" --availability-domain "$zone" \
      --subnet-id "$SUBNET" --image-id "$IMAGE" --display-name "$NAME" --assign-public-ip true \
      --shape VM.Standard.A1.Flex --shape-config '{"ocpus":2,"memoryInGBs":12}' --boot-volume-size-in-gbs 100 \
      --ssh-authorized-keys-file "$STATE/authorized_keys" --query data.id --raw-output 2>&1); then
      say "Created the bigger server in $zone"
      echo "$out" | grep '^ocid1' >"$STATE/id"
      return 0
    fi
    if grep -qi "out of host capacity" <<<"$out"; then say "$zone is full"; else say "$zone: $(tr '\n' ' ' <<<"$out" | tail -c 400)"; fi
  done
  return 1
}

route() { # big or small
  local before
  before=$([ -f "$ROUTE" ] && echo big || echo small)
  [ "$1" = "$before" ] && return 0
  if [ "$1" = big ]; then
    cat >"$ROUTE" <<R
handle {
	reverse_proxy https://$(get private_ip) {
		header_up Host $(get domain)
		transport http {
			tls_server_name $(get domain)
		}
	}
}
R
  else
    rm "$ROOT/routes/big.caddy"
  fi
  if docker exec videosave-caddy-1 caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
    say "Visitors now use the $1 server"
  else
    say "The switch to the $1 server was refused"
    [ "$1" = big ] && rm "$ROOT/routes/big.caddy"
    return 1
  fi
}

healthy() {
  [ -n "$(get domain)" ] &&
    curl -fsS -m 15 --connect-to "$(get domain):443:$(get private_ip):443" "https://$(get domain)/api/health" >/dev/null 2>&1
}

install_app() {
  on_big true 2>/dev/null || { say "Waiting for the bigger server to accept connections"; return 0; }
  case "$(on_big 'systemctl show videosave-install -p LoadState -p ActiveState --value 2>/dev/null | tr "\n" " "')" in
  "loaded active "* | "loaded activating "*) say "Still installing on the bigger server"; return 0 ;;
  esac
  sed -E "s#^SITE_DOMAIN=.*#SITE_DOMAIN=$(get domain)#; /^(TRUSTED_PROXIES|SERVER_NAME|CADDY_ROUTES)=/d" "$ROOT/.env" >"$STATE/big.env"
  printf 'TRUSTED_PROXIES=%s\nSERVER_NAME=big\nCADDY_ROUTES=/opt/videosave/routes\n' "$PRIVATE_NETWORK" >>"$STATE/big.env"
  on_big 'sudo mkdir -p /opt/videosave && sudo chown ubuntu:ubuntu /opt/videosave && umask 077 && cat >/opt/videosave/.env' <"$STATE/big.env"
  on_big 'cat >/tmp/install.sh' <"$ROOT/repo/backend/deploy/install.sh"
  on_big "sudo systemctl reset-failed videosave-install 2>/dev/null; sudo systemd-run --quiet --unit=videosave-install bash /tmp/install.sh $(cat "$ROOT/deployed")"
  say "Installing VideoSave on the bigger server"
}

main() {
  exec 8>"$ROOT/move.lock"
  flock -n 8 || exit 0
  umask 077
  mkdir -p "$STATE"
  # COMPARTMENT, SUBNET, IMAGE, ZONES and PRIVATE_NETWORK
  # shellcheck source=/dev/null
  . "$ROOT/move.conf"

  if [ -z "$(get id)" ]; then create_server || exit 0; fi

  if healthy; then
    echo 0 >"$STATE/fails"
    route big
    exit 0
  fi

  echo $(($(get fails) + 1)) >"$STATE/fails"
  if [ -f "$ROUTE" ] && [ "$(get fails)" -ge 3 ]; then route small || true; fi

  case "$(oci_ compute instance get --instance-id "$(get id)" --query 'data."lifecycle-state"' --raw-output 2>/dev/null || true)" in
  RUNNING)
    if [ -z "$(get domain)" ]; then
      local ips
      ips=$(oci_ compute instance list-vnics --instance-id "$(get id)" --query 'data[0].join(`" "`, ["private-ip", "public-ip"])' --raw-output)
      echo "${ips% *}" >"$STATE/private_ip"
      echo "$(tr . - <<<"${ips#* }").sslip.io" >"$STATE/domain"
    fi
    [ -f "$ROUTE" ] || install_app
    ;;
  STOPPED)
    say "The bigger server was stopped, starting it"
    oci_ compute instance action --instance-id "$(get id)" --action START >/dev/null
    ;;
  TERMINATED)
    say "The bigger server is gone, looking for a new one"
    route small || true
    : >"$STATE/id"; : >"$STATE/domain"; : >"$STATE/private_ip"; : >"$STATE/known_hosts"
    ;;
  esac
}

main "$@"
