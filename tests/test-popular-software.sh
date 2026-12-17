#!/usr/bin/env bash
# alltap 常用软件真实包测试：国内外互联网/社交/工具软件
# 微信/Chrome/VS Code/Discord 官方 deb → alltap 转换 + pacman 认证
# 样本需预先下载到 tests/fixtures-real/（脚本幂等校验存在性）
set -u
cd "$(dirname "$0")/.."
ROOT="$PWD"
FX="$ROOT/tests/fixtures-real"
OUT=$(mktemp -d /tmp/alltap-pop-XXXXXX)
PASS=0; FAIL=0
ok()  { echo "  ✓ $*"; PASS=$((PASS+1)); }
bad() { echo "  ✗ $*"; FAIL=$((FAIL+1)); }

echo "=== alltap 常用软件真实包测试 $(date '+%F %T') ==="

convert_pkg() { # convert_pkg <deb> <期望pkgname> <期望pkgver正则>
    local fx="$1" want="$2" verre="$3"
    local d="$OUT/$want"
    rm -rf "$d"
    if ! ./alltap "$FX/$fx" -o "$d" -q > "$OUT/log-$want" 2>&1; then
        bad "$fx 转换失败 (rc=$?)"; tail -4 "$OUT/log-$want"; return
    fi
    local pkg
    pkg=$(ls "$d"/*.pkg.tar.zst 2>/dev/null | head -1)
    [ -z "$pkg" ] && { bad "$fx 无产物"; return; }
    pacman -Qp "$pkg" > /dev/null 2>&1 || { bad "$pkg pacman 认证失败"; return; }
    ok "$fx → $(basename "$pkg") [pacman 认证通过, $(numfmt --to=iec $(stat -c%s "$pkg") 2>/dev/null)]"
    local info; info=$(bsdtar -xOf "$pkg" .PKGINFO 2>/dev/null)
    local name ver
    name=$(echo "$info" | sed -n 's/^pkgname = //p')
    ver=$(echo "$info" | sed -n 's/^pkgver = //p')
    [ "$name" = "$want" ] && ok "pkgname=$name" || bad "pkgname: 期望 $want 实得 $name"
    if [ -n "$verre" ]; then
        echo "$ver" | grep -qE "^$verre$" && ok "pkgver=$ver" || bad "pkgver: 期望匹配 $verre 实得 $ver"
    fi
    echo "$info" | sed -n 's/^depend = //p' > "$OUT/deps-$want.txt"
    echo "    依赖 ($(wc -l < "$OUT/deps-$want.txt") 条): $(tr '\n' ' ' < "$OUT/deps-$want.txt" | cut -c1-150)"
}

# ---- 微信 (腾讯官方, 国内社交) ----
[ -f "$FX/WeChatLinux_x86_64.deb" ] || { echo "  ! 微信样本缺失, 跳过"; }
if [ -f "$FX/WeChatLinux_x86_64.deb" ]; then
    convert_pkg WeChatLinux_x86_64.deb wechat "^4\.[0-9.]+-1$"
fi

# ---- Chrome (谷歌官方, 国际浏览器) ----
if [ -f "$FX/google-chrome-stable_current_amd64.deb" ]; then
    convert_pkg google-chrome-stable_current_amd64.deb google-chrome-stable "^[0-9.]+-1$"
fi

# ---- VS Code (微软官方, 国际开发工具) ----
if [ -f "$FX/VSCode.deb" ]; then
    convert_pkg VSCode.deb code "^[0-9.]+-[0-9]+$"
fi

# ---- Discord (国际社交; deb 为 stub 安装器) ----
if [ -f "$FX/Discord.deb" ]; then
    convert_pkg Discord.deb discord "^[0-9.]+-1$"
fi

# ---- 已知质量观察: 同名依赖去重缺失 ----
# Chrome/VS Code/Discord (Chromium 系) 均出现 at-spi2-core / glibc 多版本约束重复
# (如 at-spi2-core>=2.5.3 与 at-spi2-core>=2.9.90 两条并存)。pacman 语义上同名
# 依赖应合并为一条取最强约束 —— 建议修复 apk/deb 翻译器输出前去重。
echo "  (观察) Chromium 系包同名依赖重复: $(grep -c . "$OUT/deps-code.txt" 2>/dev/null) 条依赖中 $(sort "$OUT/deps-code.txt" 2>/dev/null | uniq -d | wc -l) 个同名重复"

echo "-----------------------------------------"
echo "结果: $PASS 通过, $FAIL 失败"
[ "$FAIL" -eq 0 ]
