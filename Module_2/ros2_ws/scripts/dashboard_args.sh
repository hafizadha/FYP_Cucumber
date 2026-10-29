#!/usr/bin/env bash
# Dashboard launch defaults for the Ethernet static-IP link.
#
# Source this from the run_*.sh wrappers after building their ARGS array. It
# enables dashboard_bridge unless the caller passes with_dashboard:=false and
# pins dashboard_public_host to the robot's Ethernet IP so record/live image
# URLs are reachable from the laptop. Override the host with:
#
#   DASHBOARD_PUBLIC_HOST=192.168.50.11 ./run_autonomous.sh
#
# Explicit launch arguments always win over these defaults.

DASHBOARD_PUBLIC_HOST="${DASHBOARD_PUBLIC_HOST:-192.168.50.10}"

_dashboard_has_arg() {
  local key="$1" a
  for a in "${ARGS[@]}"; do
    [[ "$a" == "${key}:="* ]] && return 0
  done
  return 1
}

apply_dashboard_defaults() {
  _dashboard_has_arg with_dashboard || ARGS+=("with_dashboard:=true")
  _dashboard_has_arg dashboard_public_host || \
    ARGS+=("dashboard_public_host:=${DASHBOARD_PUBLIC_HOST}")

  local enabled=true host="${DASHBOARD_PUBLIC_HOST}" port=8000 ws_port=8765 a
  for a in "${ARGS[@]}"; do
    case "$a" in
      with_dashboard:=*)       enabled="${a#with_dashboard:=}" ;;
      dashboard_public_host:=*) host="${a#dashboard_public_host:=}" ;;
      dashboard_http_port:=*)  port="${a#dashboard_http_port:=}" ;;
      dashboard_ws_port:=*)    ws_port="${a#dashboard_ws_port:=}" ;;
    esac
  done
  DASHBOARD_ENABLED="${enabled}"
  DASHBOARD_REST_URL="http://${host}:${port}"
  DASHBOARD_WS_URL="ws://${host}:${ws_port}/live"
}
