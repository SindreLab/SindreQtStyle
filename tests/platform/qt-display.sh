#!/usr/bin/env bash
# 在本次测试专属的显示服务运行 Qt；不读取或改动实际用户的桌面会话。
set -euo pipefail
case "${EXPECT_QPA:-}" in
  xcb)
    exec xvfb-run -a -s "-screen 0 1920x1080x24" "$@"
    ;;
  wayland)
    tmp="$(mktemp -d)"
    chmod 700 "$tmp"
    export XDG_RUNTIME_DIR="$tmp" WAYLAND_DISPLAY="qtstyle-ci"
    weston --backend=headless --renderer=pixman --width=1920 --height=1080 \
      --no-config --idle-time=0 --socket="$WAYLAND_DISPLAY" --log="$tmp/weston.log" &
    server=$!
    cleanup() {
      kill "$server" 2>/dev/null || true
      wait "$server" 2>/dev/null || true
      # 只删除本次 mktemp 建的目录。
      if [[ -d "$tmp" ]]; then rm -r -- "$tmp"; fi
    }
    trap cleanup EXIT
    for ((attempt=0; attempt<100; attempt++)); do
      [[ -S "$tmp/$WAYLAND_DISPLAY" ]] && break
      if ! kill -0 "$server" 2>/dev/null; then cat "$tmp/weston.log"; exit 1; fi
      sleep 0.1
    done
    [[ -S "$tmp/$WAYLAND_DISPLAY" ]] || { cat "$tmp/weston.log"; exit 1; }
    "$@"
    ;;
  *) exec "$@" ;;
esac
