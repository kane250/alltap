#!/usr/bin/env bash
# alltap 真实样本测试：国内镜像下载的真实包 → 全格式转换矩阵 + pacman 认证
# + .PKGINFO 关键字段断言 + 依赖映射清单输出（人工审查用）
# 样本清单见 tests/fixtures-real/（下载脚本内嵌 URL，可重复运行）
set -u
cd "$(dirname "$0")/.."
ROOT="$PWD"
FX="$ROOT/tests/fixtures-real"
OUT=$(mktemp -d /tmp/alltap-real-XXXXXX)
PASS=0; FAIL=0

say_ok()  { echo "  ✓ $*"; PASS=$((PASS+1)); }
say_bad() { echo "  ✗ $*"; FAIL=$((FAIL+1)); }

# ---- 样本下载（幂等） ----
download() { # download <文件名> <URL>
    local f="$1" u="$2"
    [ -f "$FX/$f" ] && return 0
    mkdir -p "$FX"
    curl -sL --max-time 120 "$u" -o "$FX/$f" || return 1
    [ -s "$FX/$f" ]
}

echo "=== alltap 真实样本测试 $(date '+%F %T') ==="

convert_one() { # convert_one <fixture> <期望pkgname> [pkgver断言] [depend断言正则]
    local fx="$1" want="$2" wantver="${3:-}" depre="${4:-}"
    local d="$OUT/$want"
    rm -rf "$d"
    if ! ./alltap "$FX/$fx" -o "$d" -q 2>"$OUT/err-$want.log"; then
        say_bad "$fx 转换失败: $(tail -2 "$OUT/err-$want.log" | tr '\n' ' ')"
        return
    fi
    local pkg
    pkg=$(ls "$d"/*.pkg.tar.zst 2>/dev/null | head -1)
    [ -z "$pkg" ] && { say_bad "$fx 未产出 pkg.tar.zst"; return; }
    # pacman 认证
    if ! pacman -Qp "$pkg" > /dev/null 2>&1; then
        say_bad "$pkg pacman -Qp 不认可"
        return
    fi
    say_ok "$(basename "$fx") → $(basename "$pkg") [pacman 认证通过]"
    # PKGINFO 断言
    local info
    info=$(bsdtar -xOf "$pkg" .PKGINFO 2>/dev/null)
    local gotname gotver
    gotname=$(echo "$info" | sed -n 's/^pkgname = //p')
    gotver=$(echo "$info" | sed -n 's/^pkgver = //p')
    [ "$gotname" = "$want" ] && say_ok "pkgname=$gotname" || say_bad "pkgname: 期望 $want 实得 $gotname"
    if [ -n "$wantver" ]; then
        [ "$gotver" = "$wantver" ] && say_ok "pkgver=$gotver" || say_bad "pkgver: 期望 $wantver 实得 $gotver"
    fi
    if [ -n "$depre" ]; then
        echo "$info" | sed -n 's/^depend = //p' > "$OUT/deps-$want.txt"
        if grep -qE "$depre" "$OUT/deps-$want.txt"; then
            say_ok "依赖映射命中 ($depre)"
        else
            say_bad "依赖映射未命中 ($depre)，实际: $(tr '\n' ' ' < "$OUT/deps-$want.txt")"
        fi
    fi
    # 依赖清单（人工审查）
    echo "    依赖清单: $(sed 's/^/      /' "$OUT/deps-$want.txt" 2>/dev/null | tr '\n' '|' | sed 's/|$//')"
}

# ---- deb (清华 Debian pool) ----
download tree_2.1.0-1_amd64.deb   "https://mirrors.tuna.tsinghua.edu.cn/debian/pool/main/t/tree/tree_2.1.0-1_amd64.deb"
download htop_3.2.2-2_amd64.deb  "https://mirrors.tuna.tsinghua.edu.cn/debian/pool/main/h/htop/htop_3.2.2-2_amd64.deb"
download curl_8.24.0-1_amd64.deb  "https://mirrors.tuna.tsinghua.edu.cn/debian/pool/main/c/curl/curl_8.24.0-1_amd64.deb"

echo "--- deb (Debian pool, 清华) ---"
convert_one tree_2.1.0-1_amd64.deb   tree     "2.1.0-1"        "^glibc"
convert_one htop_3.2.2-2_amd64.deb  htop     "3.2.2-2"        "glibc"
convert_one curl_8.24.0-1_amd64.deb curl     "8.24.0-1"        "glibc"

# ---- rpm (USTC Rocky 9) ----
download tree-1.8.0-10.el9.x86_64.rpm "https://mirrors.ustc.edu.cn/rocky/9/BaseOS/x86_64/os/Packages/t/tree-1.8.0-10.el9.x86_64.rpm"
download bash-5.1.8-9.el9.x86_64.rpm "https://mirrors.ustc.edu.cn/rocky/9/BaseOS/x86_64/os/Packages/b/bash-5.1.8-9.el9.x86_64.rpm"

echo "--- rpm (Rocky 9, USTC) ---"
convert_one tree-1.8.0-10.el9.x86_64.rpm tree "1.8.0-10" ""
convert_one bash-5.1.8-9.el9.x86_64.rpm bash "5.1.8-9"  ""
# rpm soname 依赖 (libc.so.6(GLIBC_xx)) 按设计一律丢弃 (Arch 按包名追踪依赖),
# 转换后 depend 应仅含非 soname 依赖 (如 filesystem 剔除后为空)
treerm="$(bsdtar -xOf "$OUT/tree/"*.pkg.tar.zst .PKGINFO 2>/dev/null | sed -n 's/^depend = //p')"
if [ -z "$treerm" ]; then say_ok "tree rpm soname 依赖按设计全丢弃 (无假依赖)"; else say_bad "tree rpm 残留 depend: $treerm"; fi
# bash rpm 的 GLIBC soname 链应去重为单一 glibc；自依赖 (/usr/bin/sh→bash) 应被剔除
bashinfo=$(bsdtar -xOf "$OUT/bash/"*.pkg.tar.zst .PKGINFO 2>/dev/null || true)
echo "$bashinfo" | sed -n 's/^depend = //p' > "$OUT/deps-bashrpm.txt"
if grep -qx "bash" "$OUT/deps-bashrpm.txt"; then say_bad "bash rpm 自依赖未剔除"; else say_ok "bash rpm 无自依赖"; fi
echo "    依赖清单: $(sed 's/^/      /' "$OUT/deps-bashrpm.txt" | tr '\n' '|' | sed 's/|$//')"

# ---- apk (清华 Alpine edge) ----
download htop-3.5.3-r0.apk "https://mirrors.tuna.tsinghua.edu.cn/alpine/edge/main/x86_64/htop-3.5.3-r0.apk"
download jq-1.8.2-r0.apk   "https://mirrors.tuna.tsinghua.edu.cn/alpine/edge/main/x86_64/jq-1.8.2-r0.apk"

echo "--- apk (Alpine edge, 清华) ---"
convert_one htop-3.5.3-r0.apk htop "" ""
convert_one jq-1.8.2-r0.apk   jq     "" ""

# ---- Slackware txz (清华) ----
download acl-2.4.0-x86_64-2.txz     "https://mirrors.tuna.tsinghua.edu.cn/slackware/slackware64-current/slackware64/a/acl-2.4.0-x86_64-2.txz"
download acpi-1.8-x86_64-2.txz      "https://mirrors.tuna.tsinghua.edu.cn/slackware/slackware64-current/slackware64/a/acpi-1.8-x86_64-2.txz"

echo "--- Slackware txz (清华) ---"
convert_one acl-2.4.0-x86_64-2.txz  acl  "2.4.0-2" ""
convert_one acpi-1.8-x86_64-2.txz   acpi "1.8-2"  ""

# ---- tarball (清华 GNU 镜像) ----
download hello-2.12.1.tar.gz "https://mirrors.tuna.tsinghua.edu.cn/gnu/hello/hello-2.12.1.tar.gz"
download tar-1.34.tar.xz     "https://mirrors.tuna.tsinghua.edu.cn/gnu/tar/tar-1.34.tar.xz"

echo "--- tarball (GNU, 清华) ---"
convert_one hello-2.12.1.tar.gz hello "2.12.1-1" ""
convert_one tar-1.34.tar.xz     tar     "1.34-1"     ""

# ---- AppImage (官方 GitHub continuous) ----
download appimagetool-x86_64.AppImage \
    "https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage"

echo "--- AppImage (官方) ---"
# AppImage 包名由文件名派生 (appimagetool-x86_64), 断言宽松
convert_one appimagetool-x86_64.AppImage appimagetool-x86_64 "" ""
ai_pkg=$(ls "$OUT/appimagetool-x86_64/"*.pkg.tar.zst 2>/dev/null | head -1)
if [ -n "$ai_pkg" ] && bsdtar -tf "$ai_pkg" 2>/dev/null | grep -q "opt/appimagetool"; then
    say_ok "AppImage 重打包到 /opt/appimagetool/"
else
    say_bad "AppImage 未重打包到 /opt 前缀"
fi

echo "-----------------------------------------"
echo "结果: $PASS 通过, $FAIL 失败"
[ "$FAIL" -eq 0 ]
