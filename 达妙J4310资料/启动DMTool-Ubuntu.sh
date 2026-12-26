#!/usr/bin/env bash
# 用法：bash 达妙J4310资料/启动DMTool-Ubuntu.sh
# 依赖：官方 Linux x86_64 DMTool AppImage 已放在同目录的 本机软件/；Ubuntu 图形会话提供 X11/XWayland。
# 说明：本机 FUSE 2 挂载不可用，优先运行已解包的 AppRun；不改系统依赖或电机配置。
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
software_dir="$script_dir/本机软件"
app_run="$software_dir/squashfs-root/AppRun"
app_image="$software_dir/DMTool-v2.2.4.0-x86_64.AppImage"

if [[ ! -d "$software_dir" ]]; then
    printf '未找到本机软件目录：%s\n' "$software_dir" >&2
    exit 1
fi

cd -- "$software_dir"
export QT_QPA_PLATFORM=xcb

if [[ -x "$app_run" ]]; then
    exec "$app_run"
fi
if [[ -x "$app_image" ]]; then
    exec "$app_image" --appimage-extract-and-run
fi

printf '未找到 DMTool 程序。请从达妙官方 motor-debugging-tool 仓库下载 Linux x86_64 版并解压到：%s\n' "$software_dir" >&2
exit 1
