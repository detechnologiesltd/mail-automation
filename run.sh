#!/usr/bin/env bash
# Gmail Forwarder — one script to install, configure, and run.
# Usage:
#   ./run.sh          Setup (if needed) + run in foreground (Ctrl+C to stop)
#   ./run.sh setup    Install deps + migrate + check credentials only
#   ./run.sh start    Run in background (logs: logs/service.log)
#   ./run.sh stop     Stop background forwarder
#   ./run.sh status   Show whether forwarder is running
#   ./run.sh restart  stop + start

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

LOCK_FILE="$ROOT/data/forwarder.lock"
VENV_DIR="$ROOT/.venv"
PYTHON="${PYTHON:-python3}"
VENV_PYTHON="$VENV_DIR/bin/python"
PIP="$VENV_DIR/bin/pip"

log() { printf '%s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

need_python() {
  if ! command -v "$PYTHON" >/dev/null 2>&1; then
    die "Python 3 not found. Install python3.11+ and try again."
  fi
  "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
    || die "Python 3.11+ required (found: $($PYTHON --version 2>&1))"
}

create_venv() {
  if [[ ! -x "$VENV_PYTHON" ]]; then
    log "Creating virtual environment..."
    "$PYTHON" -m venv "$VENV_DIR"
  fi
}

install_deps() {
  log "Installing Python dependencies..."
  "$PIP" install --upgrade pip -q
  "$PIP" install -r requirements.txt -q
}

ensure_env() {
  if [[ ! -f "$ROOT/.env" ]]; then
    if [[ -f "$ROOT/.env.example" ]]; then
      cp "$ROOT/.env.example" "$ROOT/.env"
      warn "Created .env from .env.example — edit it with your Gmail App Passwords."
    else
      die "Missing .env file. Create one with SOURCE_EMAIL, DEST_EMAIL, and app passwords."
    fi
  fi
}

prepare_dirs() {
  mkdir -p "$ROOT/data" "$ROOT/logs"
}

run_migrate() {
  log "Running database migrations..."
  "$VENV_PYTHON" manage.py migrate --noinput
}

run_check() {
  log "Checking Gmail IMAP/SMTP credentials..."
  if ! "$VENV_PYTHON" manage.py check_setup; then
    warn "check_setup failed. Edit .env (App Passwords, IMAP enabled) and run again."
    return 1
  fi
  return 0
}

is_running() {
  [[ -f "$LOCK_FILE" ]] || return 1
  local pid
  pid="$(tr -d '[:space:]' < "$LOCK_FILE")"
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

cmd_stop() {
  if is_running; then
    local pid
    pid="$(tr -d '[:space:]' < "$LOCK_FILE")"
    log "Stopping forwarder (PID $pid)..."
    kill "$pid" 2>/dev/null || true
    sleep 1
    kill -9 "$pid" 2>/dev/null || true
  else
    log "Forwarder is not running."
  fi
  rm -f "$LOCK_FILE"
  log "Stopped."
}

cmd_status() {
  if is_running; then
    log "Forwarder is RUNNING (PID $(cat "$LOCK_FILE"))"
    log "Logs: $ROOT/logs/combined.log"
  else
    log "Forwarder is NOT running."
    [[ -f "$LOCK_FILE" ]] && rm -f "$LOCK_FILE"
  fi
}

cmd_setup() {
  need_python
  create_venv
  install_deps
  ensure_env
  prepare_dirs
  run_migrate
  run_check || true
  log ""
  log "Setup complete."
  log "  Edit .env if needed, then: ./run.sh"
  log "  Or background:        ./run.sh start"
}

cmd_start_bg() {
  if is_running; then
    die "Forwarder already running (PID $(cat "$LOCK_FILE")). Use: ./run.sh stop"
  fi
  rm -f "$LOCK_FILE"
  log "Starting forwarder in background..."
  nohup "$VENV_PYTHON" manage.py run_forwarder >>"$ROOT/logs/service.log" 2>&1 &
  sleep 2
  if is_running; then
    log "Started (PID $(cat "$LOCK_FILE")). Tail logs: tail -f logs/service.log"
  else
    die "Failed to start. See logs/service.log"
  fi
}

cmd_run_fg() {
  if is_running; then
    die "Forwarder already running (PID $(cat "$LOCK_FILE")). Use: ./run.sh stop"
  fi
  log "Starting forwarder (Ctrl+C to stop)..."
  exec "$VENV_PYTHON" manage.py run_forwarder
}

main() {
  local action="${1:-run}"

  case "$action" in
    setup)
      cmd_setup
      ;;
    start)
      need_python
      create_venv
      install_deps
      ensure_env
      prepare_dirs
      run_migrate
      run_check || die "Fix .env before starting."
      cmd_start_bg
      ;;
    stop)
      cmd_stop
      ;;
    status)
      cmd_status
      ;;
    restart)
      cmd_stop || true
      need_python
      create_venv
      ensure_env
      prepare_dirs
      run_migrate
      cmd_start_bg
      ;;
    run|"")
      need_python
      create_venv
      install_deps
      ensure_env
      prepare_dirs
      run_migrate
      run_check || die "Fix .env before starting."
      cmd_run_fg
      ;;
    -h|--help|help)
      sed -n '2,12p' "$0"
      ;;
    *)
      die "Unknown command: $action (try: ./run.sh help)"
      ;;
  esac
}

main "$@"
