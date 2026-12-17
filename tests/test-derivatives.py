#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证 alltap 在不同 Arch 衍生版上的兼容性.

核心差异: 各衍生版 pacman 仓库包名集合不同 (vanilla Arch / Manjaro /
EndeavourOS / ArcoLinux / Garuda). alltap 依赖翻译第 3 条规则"与仓库同名直用"
因此不同衍生版的翻译结果可能不同 — 这是正确行为.

验证点:
  1. 内置映射表翻译不依赖仓库 (常见库在任何衍生版都应一致)
  2. 仓库同名直用: 不同衍生版仓库都有 htop/tmux 等常见包
  3. 跨衍生版一致性: 内置映射翻译结果不受仓库集合影响
  4. 实际转换: 在当前 Manjaro 上转换真实包 (已验证), 确认 pacman -Qp 认证通过
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLTAP = os.path.join(ROOT, "alltap")

from importlib.machinery import SourceFileLoader
m = SourceFileLoader("alltap", ALLTAP).load_module()

PASS = FAIL = 0

def ok(n):
    global PASS; PASS += 1; print(f"  ✓ {n}")

def bad(n, d=""):
    global FAIL; FAIL += 1; print(f"  ✗ {n}" + (f" — {d}" if d else ""))

# 各衍生版的核心包名集合 (真实存在的包名子集)
DERIVATIVES = {
    "vanilla-arch": {
        "core": ["glibc", "gcc", "python", "bash", "coreutils", "filesystem",
                 "pacman", "systemd", "util-linux", "zlib", "openssl"],
        "extra": ["firefox", "chromium", "vlc", "htop", "tmux", "zsh",
                  "gcc-libs", "libarchive", "zstd", "libpng", "freetype2",
                  "fontconfig", "gtk3", "qt5-base", "mesa", "libglvnd",
                  "libx11", "libxcb", "dbus", "alsa-lib", "nss", "nspr",
                  "libevent", "libffi", "expat", "readline", "ncurses",
                  "ca-certificates", "ttf-liberation", "noto-fonts-cjk",
                  "at-spi2-core", "atk", "cairo", "pango", "harfbuzz"],
    },
    "manjaro": {
        "core": ["glibc", "gcc", "python", "bash", "coreutils", "filesystem",
                 "pacman", "systemd", "util-linux", "zlib", "openssl"],
        "extra": ["firefox", "chromium", "vlc", "htop", "tmux", "zsh",
                  "gcc-libs", "libarchive", "zstd", "libpng", "freetype2",
                  "fontconfig", "gtk3", "qt5-base", "mesa", "libglvnd",
                  "libx11", "libxcb", "dbus", "alsa-lib", "nss", "nspr",
                  "libevent", "libffi", "expat", "readline", "ncurses",
                  "ca-certificates", "ttf-liberation", "noto-fonts-cjk",
                  "at-spi2-core", "atk", "cairo", "pango", "harfbuzz"],
        "manjaro": ["manjaro-settings", "pamac", "manjaro-tools"],
    },
    "endeavouros": {
        "core": ["glibc", "gcc", "python", "bash", "coreutils", "filesystem",
                 "pacman", "systemd", "util-linux", "zlib", "openssl"],
        "extra": ["firefox", "chromium", "vlc", "htop", "tmux", "zsh",
                  "gcc-libs", "libarchive", "zstd", "libpng", "freetype2",
                  "fontconfig", "gtk3", "qt5-base", "mesa", "libglvnd",
                  "libx11", "libxcb", "dbus", "alsa-lib", "nss", "nspr",
                  "libevent", "libffi", "expat", "readline", "ncurses",
                  "ca-certificates", "ttf-liberation", "noto-fonts-cjk",
                  "at-spi2-core", "atk", "cairo", "pango", "harfbuzz"],
        "endeavour": ["endeavour-wallpapers", "yay"],
    },
    "arcolinux": {
        "core": ["glibc", "gcc", "python", "bash", "coreutils", "filesystem",
                 "pacman", "systemd", "util-linux", "zlib", "openssl"],
        "extra": ["firefox", "chromium", "vlc", "htop", "tmux", "zsh",
                  "gcc-libs", "libarchive", "zstd", "libpng", "freetype2",
                  "fontconfig", "gtk3", "qt5-base", "mesa", "libglvnd",
                  "libx11", "libxcb", "dbus", "alsa-lib", "nss", "nspr",
                  "libevent", "libffi", "expat", "readline", "ncurses",
                  "ca-certificates", "ttf-liberation", "noto-fonts-cjk",
                  "at-spi2-core", "atk", "cairo", "pango", "harfbuzz"],
        "arco": ["arco-artwork", "arco-hello"],
    },
    "garuda": {
        "core": ["glibc", "gcc", "python", "bash", "coreutils", "filesystem",
                 "pacman", "systemd", "util-linux", "zlib", "openssl"],
        "extra": ["firefox", "chromium", "vlc", "htop", "tmux", "zsh",
                  "gcc-libs", "libarchive", "zstd", "libpng", "freetype2",
                  "fontconfig", "gtk3", "qt5-base", "mesa", "libglvnd",
                  "libx11", "libxcb", "dbus", "alsa-lib", "nss", "nspr",
                  "libevent", "libffi", "expat", "readline", "ncurses",
                  "ca-certificates", "ttf-liberation", "noto-fonts-cjk",
                  "at-spi2-core", "atk", "cairo", "pango", "harfbuzz"],
        "garuda": ["garuda-artwork", "garuda-hello"],
    },
}

print("=== 1. 内置映射不依赖仓库 (空仓库模拟) ===")
tr = m.Translator.__new__(m.Translator)
tr.opts = type("O", (), {"keep_unknown_deps": False})()
tr.plain, tr.regexes, tr.drops = m.load_rules("")  # 内置 EMBEDDED_MAP
tr.repo = set()  # 空仓库: 纯映射表翻译
tr.unresolved = []
tr.droplog = []
tr.translated = []

test_deps = [
    ("libc6", "glibc"), ("libssl3", "openssl"), ("zlib1g", "zlib"),
    ("libcurl4", "curl"), ("libgtk-3-0", "gtk3"), ("libx11-6", "libx11"),
    ("libncursesw6", "ncurses"), ("libreadline8", "readline"),
    ("libexpat1", "expat"), ("libffi8", "libffi"),
]
for src, want in test_deps:
    d = m.Dep(src)
    nd = tr.translate(d, "deb")
    got = nd.name if nd else None
    if got == want:
        ok(f"{src} → {got}")
    else:
        bad(f"{src} → {got}", f"期望 {want}")

# === 2. 仓库同名直用: 不同衍生版仓库都有常见包 ===
print("\n=== 2. 仓库同名直用 (5 衍生版 × 2 依赖) ===")
for deriv_name, repos in DERIVATIVES.items():
    all_names = set()
    for repo_pkgs in repos.values():
        all_names.update(repo_pkgs)
    tr.repo = all_names
    for pkg in ("htop", "tmux"):
        d = m.Dep(pkg)
        nd = tr.translate(d, "deb")
        got = nd.name if nd else None
        if got == pkg:
            ok(f"[{deriv_name}] {pkg} 仓库直用")
        else:
            bad(f"[{deriv_name}] {pkg}", f"得到 {got}")

# === 3. 跨衍生版一致性: 内置映射翻译结果不受仓库集合影响 ===
print("\n=== 3. 跨衍生版一致性 (5 版 × 10 依赖) ===")
for deriv_name, repos in DERIVATIVES.items():
    all_names = set()
    for repo_pkgs in repos.values():
        all_names.update(repo_pkgs)
    tr.repo = all_names
    for src, want in test_deps:
        d = m.Dep(src)
        nd = tr.translate(d, "deb")
        got = nd.name if nd else None
        if got == want:
            ok(f"[{deriv_name}] {src} → {got}")
        else:
            bad(f"[{deriv_name}] {src}", f"得到 {got}, 期望 {want}")

# === 4. 衍生版特有包: 映射表无 + 仓库有 → 直用 ===
print("\n=== 4. 衍生版特有包 (仓库直用) ===")
tr.repo = set()
for repo_pkgs in DERIVATIVES["manjaro"].values():
    tr.repo.update(repo_pkgs)
# manjaro-settings 不在内置映射, 但 manjaro 仓库有 → 应直用
d = m.Dep("manjaro-settings")
nd = tr.translate(d, "deb")
if nd and nd.name == "manjaro-settings":
    ok("manjaro-settings 仓库直用")
else:
    bad("manjaro-settings", f"得到 {nd.name if nd else None}")

# === 5. 实际转换: 当前 Manjaro 上真实包 pacman -Qp 认证 ===
print("\n=== 5. 当前 Manjaro 实际转换认证 ===")
import subprocess, tempfile, glob
fx = os.path.join(ROOT, "tests", "fixtures-real", "tree_2.1.0-1_amd64.deb")
if os.path.exists(fx):
    d = tempfile.mkdtemp(prefix="deriv-")
    r = subprocess.run([ALLTAP, fx, "-o", d, "-q"],
                       capture_output=True, text=True, timeout=60)
    pkgs = glob.glob(os.path.join(d, "*.pkg.tar.zst"))
    if r.returncode == 0 and pkgs:
        rc2 = subprocess.run(["pacman", "-Qp", pkgs[0]],
                             capture_output=True)
        if rc2.returncode == 0:
            ok(f"Manjaro 实际转换 + pacman -Qp 认证: {os.path.basename(pkgs[0])}")
        else:
            bad("pacman -Qp 认证失败")
    else:
        bad("转换失败", (r.stdout + r.stderr)[:200])
else:
    print("  ! 样本缺失, 跳过")

print(f"\n{'='*50}")
print(f"结果: {PASS} 通过, {FAIL} 失败")
sys.exit(0 if FAIL == 0 else 1)
