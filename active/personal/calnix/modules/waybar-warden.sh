#!/usr/bin/env bash
# Waybar backend exposing Warden mesh + local host health in the top bar.
#
# Data comes from the local wardend HTTP API (127.0.0.1:9090):
#   /warden/status  local checks + configured peers
#   /warden/peers   cached reports received from other Wardens
# No elevated privileges are required.
#
# Modes:
#   json  (default) emit the waybar custom-module JSON for the status chip
#   menu            rofi list of mesh + local checks; selecting a check shows
#                   its message, plus an entry to apply a pending rebuild
set -euo pipefail

API="${WARDEN_API:-http://127.0.0.1:9090/warden/status}"
PEERS_API="${WARDEN_PEERS_API:-http://127.0.0.1:9090/warden/peers}"
FLAKE_DIR="${CALNIX_FLAKE_DIR:-/home/calvin/calnix}"
MAX_AGE="${WARDEN_PEER_MAX_AGE:-180}"
MODE="${1:-json}"

# Rebuild is pending when the flake working tree is newer than the running
# generation (the /nix/var/nix/profiles/system link is rewritten on each switch).
rebuild_pending() {
  local sys newest
  sys=$(stat -c %Y /nix/var/nix/profiles/system 2>/dev/null || echo 0)
  newest=$(find "$FLAKE_DIR" -type f \( -name '*.nix' -o -name 'flake.lock' \) \
    -printf '%T@\n' 2>/dev/null \
    | awk 'BEGIN { m = 0 } { v = $1 + 0; if (v > m) m = v } END { printf "%d", m }')
  newest=${newest:-0}
  if [ "$newest" -gt $((sys + 60)) ]; then
    echo pending
  else
    echo synced
  fi
}

DATA=$(curl -fsS --max-time 3 "$API" 2>/dev/null || true)
PEERS=$(curl -fsS --max-time 3 "$PEERS_API" 2>/dev/null || true)
[ -n "$PEERS" ] || PEERS='{"peers":{}}'

if [ -z "$DATA" ]; then
  if [ "$MODE" = "menu" ]; then
    notify-send -a Warden "Warden unavailable" "wardend is not responding on 127.0.0.1:9090"
    exit 0
  fi
  jq -cn --arg t "🛡 Warden n/a" \
    --arg tt "wardend is not responding on 127.0.0.1:9090" \
    '{text: $t, alt: "down", class: "unknown", tooltip: $tt}'
  exit 0
fi

SELF_HOST=$(jq -r '._peer.hostname // "this-host"' <<<"$DATA")
SELF_OVERALL=$(jq -r '.summary.overall // "unknown"' <<<"$DATA")
SELF_CHECKS=$(jq -r '.summary.check_count // ((.checks // {}) | length)' <<<"$DATA")
NOW=$(date +%s)

# Configured peers come from the local Warden config, exposed by wardend.
CONFIGURED=$(jq -r '._configured_peers[]? // empty' <<<"$DATA" 2>/dev/null || true)
if [ -z "$CONFIGURED" ]; then
  CONFIGURED=$(jq -r '.peers | keys[]? // empty' <<<"$PEERS" 2>/dev/null || true)
fi

TOTAL=1
UP=0
HOST_LINES=""
if [ "$SELF_OVERALL" = "healthy" ]; then
  UP=1
  HOST_LINES="✔ ${SELF_HOST} (this host): healthy, ${SELF_CHECKS} checks"
else
  HOST_LINES="✖ ${SELF_HOST} (this host): ${SELF_OVERALL}, ${SELF_CHECKS} checks"
fi

if [ -n "$CONFIGURED" ]; then
  while IFS= read -r peer; do
    [ -n "$peer" ] || continue
    TOTAL=$((TOTAL + 1))
    p_status=$(jq -r --arg p "$peer" '.peers[$p].status // "unknown"' <<<"$PEERS")
    p_ts=$(jq -r --arg p "$peer" '.peers[$p].timestamp // ""' <<<"$PEERS")
    p_summary=$(jq -r --arg p "$peer" '(.peers[$p].summary // "") | if type == "string" then . else tojson end' <<<"$PEERS")
    [ -n "$p_summary" ] || p_summary="no summary"
    age=""
    if [ -n "$p_ts" ]; then
      epoch=$(date -d "$p_ts" +%s 2>/dev/null || echo 0)
      if [ "$epoch" -gt 0 ]; then
        age=$((NOW - epoch))
        [ "$age" -ge 0 ] || age=0
      fi
    fi
    fresh=false
    if [ -n "$age" ] && [ "$age" -le "$MAX_AGE" ]; then
      fresh=true
    fi
    if [ "$p_status" = "healthy" ] && [ "$fresh" = true ]; then
      UP=$((UP + 1))
      HOST_LINES="${HOST_LINES}"$'\n'"✔ ${peer}: ${p_status} (${age}s ago) — ${p_summary}"
    elif [ -z "$age" ]; then
      HOST_LINES="${HOST_LINES}"$'\n'"✖ ${peer}: ${p_status} (no report received)"
    else
      HOST_LINES="${HOST_LINES}"$'\n'"✖ ${peer}: ${p_status} (last report ${age}s ago, stale >${MAX_AGE}s) — ${p_summary}"
    fi
  done <<<"$CONFIGURED"
fi

if [ "$UP" -eq "$TOTAL" ]; then
  CLASS="ok"
elif [ "$UP" -gt 0 ]; then
  CLASS="warn"
else
  CLASS="fail"
fi
[ "$SELF_OVERALL" = "degraded" ] && [ "$CLASS" = "ok" ] && CLASS="warn"

# ── click menu ──────────────────────────────────────────────────────
if [ "$MODE" = "menu" ]; then
  REBUILD=$(rebuild_pending)
  entries=$(printf '%s\n' "$HOST_LINES")
  check_entries=$(jq -r '.checks | to_entries[] |
    (if .value.status == "pass" then "✔"
     elif .value.status == "warn" then "⚠"
     elif .value.status == "fail" then "✖"
     else "?" end) + "  " + .key + "  —  " + (.value.message // "")' <<<"$DATA")
  entries="${entries}"$'\n'"${check_entries}"
  if [ "$REBUILD" = "pending" ]; then
    entries="${entries}"$'\n'"⇅  Apply pending rebuild  —  sudo warden-rebuild"
  fi
  choice=$(printf '%s\n' "$entries" | rofi -dmenu -i -p "Warden: ${UP}/${TOTAL} up") || exit 0
  [ -n "${choice:-}" ] || exit 0
  case "$choice" in
    "⇅"*)
      kitty -e sudo warden-rebuild ;;
    *)
      notify-send -a Warden "Warden status" "$(printf '%s' "$choice" | sed -E 's/^[^ ]+ +([^ ]+) +— +(.*)$/\1: \2/')" ;;
  esac
  exit 0
fi

# ── status chip ─────────────────────────────────────────────────────
REBUILD=$(rebuild_pending)
TEXT="🛡 ${UP}/${TOTAL} up"
[ "$REBUILD" = "pending" ] && TEXT="$TEXT ⇅"

TOOLTIP=$(jq -r --arg overall "$SELF_OVERALL" --arg rebuild "$REBUILD" --arg lines "$HOST_LINES" '
  "Warden mesh — local " + $overall + "\n" +
  $lines + "\n\n" +
  (.checks | to_entries | map(
     (if .value.status == "pass" then "✔"
      elif .value.status == "warn" then "⚠"
      elif .value.status == "fail" then "✖"
      else "?" end)
     + " " + .key + ": " + (.value.message // "")) | join("\n"))
  + "\n\nlast rebuild: " + (.generation.last_rebuild.timestamp // "never")
  + "\nflake: " + $rebuild
  + "\n\nclick: status menu"' <<<"$DATA")

jq -cn --arg t "$TEXT" --arg c "$CLASS" --arg tt "$TOOLTIP" \
  '{text: $t, alt: $c, class: $c, tooltip: $tt}'
