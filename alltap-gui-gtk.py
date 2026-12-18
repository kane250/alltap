#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
alltap-gui — GTK4/Libadwaita GUI for alltap
把 (几乎) 所有 Linux 软件包转换成 Arch Linux 包 — 图形界面

参照 debtap-gui-gtk 架构, 适配 alltap 的多格式支持:
  .deb .rpm .apk .tgz/.txz .AppImage .tar.* .pkg.tar.zst

支持拖放多文件、后台转换线程、自动安装、设置持久化、多语言。
"""

import sys
import traceback
import gi
import subprocess
import os
import threading
import json
import shutil
import locale
import re

os.chdir(os.path.dirname(os.path.abspath(__file__)))
abspath = os.path.abspath(__file__)
dname = os.path.dirname(abspath)
sys.path.append(dname)

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gio, Gdk, GLib

# ─── 配置 ───
CONFIG_DIR = os.path.expanduser("~/.config/alltapgui")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "auto_install": False,
    "auto_close": False,
    "always_close": False,
    "delete_source": False,
    "keep_unknown_deps": False,
    "wipeout": False,
    "pseudo": False,
    "no_scripts": False,
    "dry_run": False,
}

def load_config():
    if not os.path.exists(CONFIG_FILE):
        return DEFAULT_CONFIG.copy()
    try:
        with open(CONFIG_FILE, "r") as f:
            cfg = json.load(f)
            # 合并缺失的键
            for k, v in DEFAULT_CONFIG.items():
                if k not in cfg:
                    cfg[k] = v
            return cfg
    except Exception:
        return DEFAULT_CONFIG.copy()

def save_config(config):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

# ─── 语言 ───
LANGS = {
    "en": {
        "title": "alltap GUI",
        "desc": "Select one or more package files, or drag and drop here\n.deb .rpm .apk .tgz .AppImage .tar.gz .pkg.tar.zst",
        "btn_select": "Select Files",
        "update_db": "Refresh Repo Cache",
        "loading": "Converting...\nPlease wait.",
        "installing": "Installing packages...\nPlease enter your password.",
        "success": "Conversion completed successfully!",
        "install_success": "Packages installed successfully!",
        "err_cmd": "Error: 'alltap' not found in system! Please install it first.",
        "install_err": "Installation cancelled or an error occurred.",
        "dialog_title": "Information",
        "settings": "Settings",
        "general_group": "General Settings",
        "install_group": "Conversion Options",
        "auto_install": "Automatically install packages after conversion",
        "auto_close": "Auto-close after conversion if opened from file",
        "always_close": "Always close program after conversion",
        "delete_source": "Delete original package files after conversion",
        "keep_unknown_deps": "Keep untranslatable dependencies (by name)",
        "wipeout": "Wipeout: strip all dependency version constraints",
        "pseudo": "Pseudo mode: 32-bit deb -> pseudo 64-bit package",
        "no_scripts": "Do not port install/uninstall scripts",
        "dry_run": "Dry run: show install plan, do not actually install",
        "set_default": "Set as Default for package files",
        "remove_default": "Remove Default",
        "set_default_success": "App set as default successfully!",
        "remove_default_success": "Default app setting removed!",
        "deleted_msg": "\nOriginal files deleted.",
        "copy_success": "Command copied to clipboard!",
        "info_title": "How to Install?",
        "info_footer": "<span size='small'>Developer: kane250\nLicense: GPL-3.0-or-later\nProject: https://github.com/kane250/alltap</span>",
        "info_lbl_pacman": "If auto-install is disabled, use this command:",
        "info_lbl_pamac": "Or you can use the 'pamac' GUI tool. To install:",
        "multi_pkg": "Multiple packages selected: {n} files",
        "batch_start": "Batch conversion: {n} files",
        "batch_done": "Batch complete: {ok} succeeded, {fail} failed",
    },
    "zh": {
        "title": "alltap 界面",
        "desc": "选择一个或多个软件包文件, 或拖放到这里\n.deb .rpm .apk .tgz .AppImage .tar.gz .pkg.tar.zst",
        "btn_select": "选择文件",
        "update_db": "刷新仓库缓存",
        "loading": "正在转换...\n请稍候。",
        "installing": "正在安装包...\n请输入您的密码。",
        "success": "转换成功完成!",
        "install_success": "包已成功安装到系统!",
        "err_cmd": "错误: 系统中未找到 'alltap'! 请先安装。",
        "install_err": "安装已取消或发生错误。",
        "dialog_title": "信息",
        "settings": "设置",
        "general_group": "常规设置",
        "install_group": "转换选项",
        "auto_install": "转换后自动安装包",
        "auto_close": "如果从文件打开, 转换后自动关闭",
        "always_close": "转换后始终关闭程序",
        "delete_source": "转换后删除原始包文件",
        "keep_unknown_deps": "保留无法翻译的依赖 (按原名保留)",
        "wipeout": "清除模式: 去除所有依赖版本约束",
        "pseudo": "伪模式: 32 位 deb → 伪 64 位包",
        "no_scripts": "不移植安装/卸载脚本",
        "dry_run": "预演模式: 显示安装计划, 不实际安装",
        "set_default": "设为软件包文件的默认程序",
        "remove_default": "取消默认",
        "set_default_success": "应用已成功设为默认!",
        "remove_default_success": "默认应用设置已取消!",
        "deleted_msg": "\n原始文件已删除。",
        "copy_success": "命令已复制到剪贴板!",
        "info_title": "如何安装?",
        "info_footer": "<span size='small'>开发者: kane250\n许可证: GPL-3.0-or-later\n项目: https://github.com/kane250/alltap</span>",
        "info_lbl_pacman": "如果禁用了自动安装, 请使用此命令:",
        "info_lbl_pamac": "或者您可以使用 'pamac' 图形界面工具:",
        "multi_pkg": "已选择多个包: {n} 个文件",
        "batch_start": "批量转换: {n} 个文件",
        "batch_done": "批量完成: {ok} 成功, {fail} 失败",
    },
    "tr": {
        "title": "alltap Arayüzü",
        "desc": "Bir veya daha fazla paket dosyası seçin veya buraya sürükleyin\n.deb .rpm .apk .tgz .AppImage .tar.gz .pkg.tar.zst",
        "btn_select": "Dosya Se￧",
        "update_db": "Depo Önbelleğini Yenile",
        "loading": "Dönüştürülüyor...\nLütfen bekleyin.",
        "installing": "Paketler kuruluyor...\nLütfen şifrenizi girin.",
        "success": "Dönüştürme başarıyla tamamlandı!",
        "install_success": "Paketler başarıyla sisteme kuruldu!",
        "err_cmd": "Hata: Sistemde 'alltap' bulunamadı! Lütfen önce kurun.",
        "install_err": "Kurulum iptal edildi veya bir hata oluştu.",
        "dialog_title": "Bilgi",
        "settings": "Ayarlar",
        "general_group": "Genel Ayarlar",
        "install_group": "Dönüştürme Seçenekleri",
        "auto_install": "Dönüştürmeden sonra paketleri otomatik kur",
        "auto_close": "Dosyadan açıldıysa işlem sonrası otomatik kapat",
        "always_close": "İşlem sonrası programı her zaman kapat",
        "delete_source": "Dönüştürmeden sonra orijinal paket dosyalarını sil",
        "keep_unknown_deps": "Çevrilemeyen bağımlılıkları orijinal adıyla sakla",
        "wipeout": "Temizleme: tüm bağımlılık sürüm kısıtlamalarını kaldır",
        "pseudo": "Yapay mod: 32-bit deb -> yapay 64-bit paket",
        "no_scripts": "Kurulum/kaldırma betiklerini taşıma",
        "dry_run": "Kurums mod: kurulum planını göster, fiilen kurma",
        "set_default": "Paket dosyaları için varsayılan yap",
        "remove_default": "Varsayılanlığı Kaldır",
        "set_default_success": "Uygulama varsayılan olarak ayarlandı!",
        "remove_default_success": "Varsayılanlık kaldırıldı!",
        "deleted_msg": "\nOrijinal dosyalar silindi.",
        "copy_success": "Komut kopyalandı!",
        "info_title": "Nasıl Kurulur?",
        "info_footer": "<span size='small'>Geliştiren: kane250\nLisans: GPL-3.0-or-later\nProje: https://github.com/kane250/alltap</span>",
        "info_lbl_pacman": "Otomatik kurulumu kapattıysanız bu komutu kullanın:",
        "info_lbl_pamac": "Veya grafik arayüzlü 'pamac' aracını kullanabilirsiniz:",
        "multi_pkg": "Birden çok paket seçildi: {n} dosya",
        "batch_start": "Toplu dönüştürme: {n} dosya",
        "batch_done": "Toplu tamamlandı: {ok} başarılı, {fail} başarısız",
    },
}

# 支持的包格式后缀
SUPPORTED_EXTS = (".deb", ".rpm", ".apk", ".tgz", ".txz", ".appimage",
                  ".tar.gz", ".tar.xz", ".tar.zst", ".tar.bz2", ".tar",
                  ".pkg.tar.zst", ".pkg.tar.xz", ".pkg.tar.gz", ".pkg.tar")

# 对应的 MIME 类型
MIME_TYPES = [
    "application/vnd.debian.binary-package",
    "application/x-rpm",
    "application/vnd.alpine.linuix-package",
    "application/x-tarz",
    "application/x-appimage",
    "application/x-compressed-tar",
    "application/x-tar",
]

APP_ID = "com.kane.alltapgui"

# ─── 设置对话框 ───
class SettingsDialog(Adw.PreferencesWindow):
    def __init__(self, parent_window, lang, config):
        super().__init__(transient_for=parent_window)
        self.parent_window = parent_window
        self.lang = lang
        self.config = config

        self.set_title(LANGS[lang]["settings"])
        self.set_default_size(520, 520)

        page = Adw.PreferencesPage()
        self.add(page)

        # 常规设置
        group_general = Adw.PreferencesGroup(title=LANGS[lang]["general_group"])
        page.add(group_general)

        self.row_auto_close = Adw.ActionRow(title=LANGS[lang]["auto_close"])
        self.sw_auto_close = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_auto_close.set_active(config.get("auto_close", False))
        self.row_auto_close.add_suffix(self.sw_auto_close)
        group_general.add(self.row_auto_close)

        self.row_always_close = Adw.ActionRow(title=LANGS[lang]["always_close"])
        self.sw_always_close = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_always_close.set_active(config.get("always_close", False))
        self.row_always_close.add_suffix(self.sw_always_close)
        group_general.add(self.row_always_close)

        self.row_delete_src = Adw.ActionRow(title=LANGS[lang]["delete_source"])
        self.sw_delete_src = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_delete_src.set_active(config.get("delete_source", False))
        self.row_delete_src.add_suffix(self.sw_delete_src)
        group_general.add(self.row_delete_src)

        # 转换选项
        group_install = Adw.PreferencesGroup(title=LANGS[lang]["install_group"])
        page.add(group_install)

        self.row_auto_inst = Adw.ActionRow(title=LANGS[lang]["auto_install"])
        self.sw_auto_inst = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_auto_inst.set_active(config.get("auto_install", False))
        self.row_auto_inst.add_suffix(self.sw_auto_inst)
        group_install.add(self.row_auto_inst)

        self.row_keep_deps = Adw.ActionRow(title=LANGS[lang]["keep_unknown_deps"])
        self.sw_keep_deps = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_keep_deps.set_active(config.get("keep_unknown_deps", False))
        self.row_keep_deps.add_suffix(self.sw_keep_deps)
        group_install.add(self.row_keep_deps)

        self.row_wipeout = Adw.ActionRow(title=LANGS[lang]["wipeout"])
        self.sw_wipeout = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_wipeout.set_active(config.get("wipeout", False))
        self.row_wipeout.add_suffix(self.sw_wipeout)
        group_install.add(self.row_wipeout)

        self.row_pseudo = Adw.ActionRow(title=LANGS[lang]["pseudo"])
        self.sw_pseudo = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_pseudo.set_active(config.get("pseudo", False))
        self.row_pseudo.add_suffix(self.sw_pseudo)
        group_install.add(self.row_pseudo)

        self.row_no_scripts = Adw.ActionRow(title=LANGS[lang]["no_scripts"])
        self.sw_no_scripts = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_no_scripts.set_active(config.get("no_scripts", False))
        self.row_no_scripts.add_suffix(self.sw_no_scripts)
        group_install.add(self.row_no_scripts)

        self.row_dry_run = Adw.ActionRow(title=LANGS[lang]["dry_run"])
        self.sw_dry_run = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sw_dry_run.set_active(config.get("dry_run", False))
        self.row_dry_run.add_suffix(self.sw_dry_run)
        group_install.add(self.row_dry_run)

        # 系统设置
        group_system = Adw.PreferencesGroup()
        page.add(group_system)

        self.btn_default = Gtk.Button()
        self.btn_default.set_margin_top(15)
        self.btn_default.add_css_class("suggested-action")
        self.btn_default.connect("clicked", self.on_toggle_default)
        self.update_default_button_ui()
        group_system.add(self.btn_default)

        # 连接开关信号
        self.sw_auto_close.connect("notify::active", self._save)
        self.sw_always_close.connect("notify::active", self._save)
        self.sw_delete_src.connect("notify::active", self._save)
        self.sw_auto_inst.connect("notify::active", self._save)
        self.sw_keep_deps.connect("notify::active", self._save)
        self.sw_wipeout.connect("notify::active", self._save)
        self.sw_pseudo.connect("notify::active", self._save)
        self.sw_no_scripts.connect("notify::active", self._save)
        self.sw_dry_run.connect("notify::active", self._save)

    def _save(self, *_args):
        self.config["auto_close"] = self.sw_auto_close.get_active()
        self.config["always_close"] = self.sw_always_close.get_active()
        self.config["delete_source"] = self.sw_delete_src.get_active()
        self.config["auto_install"] = self.sw_auto_inst.get_active()
        self.config["keep_unknown_deps"] = self.sw_keep_deps.get_active()
        self.config["wipeout"] = self.sw_wipeout.get_active()
        self.config["pseudo"] = self.sw_pseudo.get_active()
        self.config["no_scripts"] = self.sw_no_scripts.get_active()
        self.config["dry_run"] = self.sw_dry_run.get_active()
        save_config(self.config)

    def is_app_default(self):
        try:
            res = subprocess.run(["xdg-mime", "query", "default",
                                  "application/vnd.debian.binary-package"],
                                 capture_output=True, text=True)
            return APP_ID in res.stdout
        except Exception:
            return False

    def update_default_button_ui(self):
        if self.is_app_default():
            self.btn_default.set_label(LANGS[self.lang]["remove_default"])
            self.btn_default.remove_css_class("suggested-action")
            self.btn_default.add_css_class("destructive-action")
        else:
            self.btn_default.set_label(LANGS[self.lang]["set_default"])
            self.btn_default.remove_css_class("destructive-action")
            self.btn_default.add_css_class("suggested-action")

    def on_toggle_default(self, btn):
        desktop_path = os.path.expanduser(
            f"~/.local/share/applications/{APP_ID}.desktop")
        if self.is_app_default():
            if os.path.exists(desktop_path):
                os.remove(desktop_path)
            subprocess.run(["xdg-mime", "default", "",
                            "application/vnd.debian.binary-package"])
            self.parent_window.show_toast(LANGS[self.lang]["remove_default_success"])
        else:
            script_path = os.path.abspath(sys.argv[0])
            mime_line = ";".join(MIME_TYPES)
            desktop_entry = (
                f"[Desktop Entry]\n"
                f"Name=alltap GUI\n"
                f"Exec=python3 \"{script_path}\" %F\n"
                f"Type=Application\n"
                f"Terminal=false\n"
                f"MimeType={mime_line};\n"
                f"Categories=System;Utility;\n"
            )
            os.makedirs(os.path.dirname(desktop_path), exist_ok=True)
            with open(desktop_path, "w") as f:
                f.write(desktop_entry)
            # 注册第一个 MIME 类型作为默认
            subprocess.run(["xdg-mime", "default", APP_ID + ".desktop",
                            "application/vnd.debian.binary-package"])
            self.parent_window.show_toast(LANGS[self.lang]["set_default_success"])
        self.update_default_button_ui()

# ─── 主窗口 ───
class AlltapWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.config = load_config()
        self.opened_from_file = False
        self.current_files = []
        self.work_dir = None
        self.zst_files_before = set()
        self.is_converting = False

        # 语言选择
        self.lang_keys = ["en", "zh", "tr"]
        lang_display_names = ["English", "中文", "Türkçe"]

        self.current_lang = "en"
        default_index = 0
        try:
            sys_lang, _ = locale.getlocale()
            if sys_lang:
                short_lang = sys_lang[:2].lower()
                if short_lang in self.lang_keys:
                    self.current_lang = short_lang
                    default_index = self.lang_keys.index(short_lang)
        except Exception:
            pass

        self.set_title(LANGS[self.current_lang]["title"])
        self.set_default_size(500, 500)

        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)

        view = Adw.ToolbarView()
        self.toast_overlay.set_child(view)

        header = Adw.HeaderBar()

        self.btn_info = Gtk.Button()
        self.btn_info.set_icon_name("dialog-information-symbolic")
        self.btn_info.connect("clicked", self.on_info_clicked)
        header.pack_start(self.btn_info)

        self.btn_update = Gtk.Button()
        self.btn_update.set_icon_name("view-refresh-symbolic")
        self.btn_update.connect("clicked", self.on_update_db_clicked)
        header.pack_start(self.btn_update)

        self.lang_model = Gtk.StringList.new(lang_display_names)
        self.lang_dropdown = Gtk.DropDown.new(model=self.lang_model, expression=None)
        self.lang_dropdown.set_selected(default_index)
        self.lang_dropdown.set_valign(Gtk.Align.CENTER)
        self.lang_dropdown.connect("notify::selected", self.on_lang_changed)
        header.pack_end(self.lang_dropdown)

        self.btn_settings = Gtk.Button()
        self.btn_settings.set_icon_name("emblem-system-symbolic")
        self.btn_settings.connect("clicked", self.on_settings_clicked)
        header.pack_end(self.btn_settings)

        view.add_top_bar(header)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        view.set_content(self.stack)

        # ── 主页面 ──
        self.page_main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.page_main.set_valign(Gtk.Align.CENTER)

        self.status_page = Adw.StatusPage()
        self.status_page.set_icon_name("system-software-install")
        self.page_main.append(self.status_page)

        self.btn_select = Gtk.Button()
        self.btn_select.add_css_class("suggested-action")
        self.btn_select.add_css_class("pill")
        self.btn_select.set_halign(Gtk.Align.CENTER)
        self.btn_select.connect("clicked", self.on_open_file_dialog)
        self.page_main.append(self.btn_select)

        # 拖放支持: 接受多个文件
        drop_target = Gtk.DropTarget.new(type=Gio.File.__gtype__,
                                         actions=Gdk.DragAction.COPY)
        drop_target.connect("drop", self.on_file_drop)
        self.page_main.add_controller(drop_target)

        self.stack.add_named(self.page_main, "main")

        # ── 转换中页面 ──
        self.page_loading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.page_loading.set_valign(Gtk.Align.CENTER)
        self.spinner = Gtk.Spinner()
        self.spinner.set_size_request(64, 64)
        self.page_loading.append(self.spinner)
        self.loading_label = Gtk.Label()
        self.page_loading.append(self.loading_label)
        self.stack.add_named(self.page_loading, "loading")

        self.update_ui_text()

        # 命令行参数: 支持多文件
        if len(sys.argv) > 1:
            valid = [a for a in sys.argv[1:]
                     if os.path.basename(a).lower().endswith(SUPPORTED_EXTS)]
            if valid:
                self.opened_from_file = True
                self.current_files = [os.path.abspath(a) for a in valid]
                GLib.idle_add(self.start_conversion_batch)

    def copy_to_clipboard(self, text):
        clipboard = self.get_clipboard()
        clipboard.set(text)
        self.show_toast(LANGS[self.current_lang]["copy_success"])

    def on_info_clicked(self, button):
        dialog = Adw.MessageDialog.new(self, LANGS[self.current_lang]["info_title"], "")
        dialog.set_body_use_markup(True)
        dialog.set_body(LANGS[self.current_lang]["info_footer"])
        dialog.add_response("ok", "OK")
        dialog.connect("response", lambda d, res: d.close())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(15)

        lbl1 = Gtk.Label(label=LANGS[self.current_lang]["info_lbl_pacman"])
        lbl1.set_halign(Gtk.Align.START)
        box.append(lbl1)

        row1 = Adw.ActionRow(title="sudo pacman -U <file_name>.pkg.tar.zst")
        btn1 = Gtk.Button(icon_name="edit-copy-symbolic", valign=Gtk.Align.CENTER)
        btn1.add_css_class("flat")
        btn1.connect("clicked",
                     lambda b: self.copy_to_clipboard("sudo pacman -U <file_name>.pkg.tar.zst"))
        row1.add_suffix(btn1)
        box.append(row1)

        lbl2 = Gtk.Label(label=LANGS[self.current_lang]["info_lbl_pamac"])
        lbl2.set_halign(Gtk.Align.START)
        lbl2.set_margin_top(10)
        box.append(lbl2)

        row2 = Adw.ActionRow(title="sudo pacman -S pamac-aur")
        btn2 = Gtk.Button(icon_name="edit-copy-symbolic", valign=Gtk.Align.CENTER)
        btn2.add_css_class("flat")
        btn2.connect("clicked",
                     lambda b: self.copy_to_clipboard("sudo pacman -S pamac-aur"))
        row2.add_suffix(btn2)
        box.append(row2)

        dialog.set_extra_child(box)
        dialog.present()

    def on_settings_clicked(self, button):
        dialog = SettingsDialog(self, self.current_lang, self.config)
        dialog.present()

    def update_ui_text(self):
        l = LANGS[self.current_lang]
        self.set_title(l["title"])
        self.status_page.set_title(l["title"])
        self.status_page.set_description(l["desc"])
        self.btn_select.set_label(l["btn_select"])
        self.loading_label.set_text(l["loading"])

    def on_lang_changed(self, dropdown, pspec):
        selected_index = dropdown.get_selected()
        self.current_lang = self.lang_keys[selected_index]
        self.update_ui_text()

    def on_update_db_clicked(self, button):
        terminals = ["kgx", "gnome-terminal", "konsole", "kitty", "alacritty",
                     "xfce4-terminal", "ghosty"]
        found = False
        for t in terminals:
            if shutil.which(t):
                cmd = [t]
                if t in ("kgx", "gnome-terminal"):
                    cmd += ["--", "sudo", "alltap", "--refresh"]
                else:
                    cmd += ["-e", "sudo", "alltap", "--refresh"]
                subprocess.Popen(cmd)
                found = True
                break
        if not found:
            self.show_error_dialog("Terminal not found! Run: sudo alltap --refresh")
        else:
            self.show_toast(LANGS[self.current_lang]["update_db"] + "...")

    def on_file_drop(self, drop_target, value, x, y):
        path = value.get_path()
        if path and os.path.basename(path).lower().endswith(SUPPORTED_EXTS):
            self.current_files.append(path)
            self.start_conversion_batch()
        else:
            self.show_toast(LANGS[self.current_lang]["err_deb"] if "err_deb" in LANGS[self.current_lang] else "Error: Unsupported file format!")
        return True

    def on_open_file_dialog(self, button):
        dialog = Gtk.FileDialog.new()
        dialog.set_title(LANGS[self.current_lang]["btn_select"])
        # 过滤器: 支持所有格式
        f = Gtk.FileFilter()
        for ext in SUPPORTED_EXTS:
            f.add_pattern("*" + ext)
        f.set_name("Package files (.deb .rpm .apk .tgz .AppImage .tar.gz .pkg.tar.zst)")
        dialog.set_filters([f])
        dialog.open_multiple(self, None, self.on_files_selected)

    def on_files_selected(self, dialog, result):
        try:
            files = dialog.open_multiple_finish(result)
            if files:
                self.current_files = [f.get_path() for f in files]
                self.start_conversion_batch()
        except Exception:
            pass

    def get_zst_files(self, directory):
        return set(f for f in os.listdir(directory) if f.endswith(".pkg.tar.zst"))

    # ─── 批量转换 ───
    def start_conversion_batch(self):
        if self.is_converting:
            return
        if not shutil.which("alltap"):
            self.show_error_dialog(LANGS[self.current_lang]["err_cmd"])
            return

        self.is_converting = True
        self.work_dir = os.path.dirname(self.current_files[0]) if self.current_files else "."
        self.zst_files_before = self.get_zst_files(self.work_dir)

        l = LANGS[self.current_lang]
        self.loading_label.set_text(l["batch_start"].format(n=len(self.current_files)))
        self.spinner.start()
        self.stack.set_visible_child_name("loading")

        threading.Thread(target=self.run_batch_thread, daemon=True).start()

    def run_batch_thread(self):
        try:
            cmd = self._build_alltap_cmd()
            log_file = os.path.join(self.work_dir or ".", "alltap-gui.log")
            with open(log_file, "w") as logf:
                proc = subprocess.run(cmd, cwd=self.work_dir or ".",
                                      capture_output=True, text=True,
                                      input="y\n" if not self.config.get("dry_run") else "",
                                      timeout=3600)
            success = (proc.returncode == 0)
            msg = ""
            if success:
                l = LANGS[self.current_lang]
                msg = l["success"]
            else:
                msg = (proc.stderr or proc.stdout or "Unknown error").strip()[:500]
            GLib.idle_add(self.on_batch_done, success, msg, log_file)
        except subprocess.TimeoutExpired:
            GLib.idle_add(self.on_batch_done, False, "Conversion timed out (1h)")
        except Exception as e:
            GLib.idle_add(self.on_batch_done, False, str(e))

    def _build_alltap_cmd(self):
        """根据配置构建 alltap 命令行"""
        cmd = ["alltap"]
        cfg = self.config

        if cfg.get("keep_unknown_deps"):
            cmd.append("-k")
        if cfg.get("wipeout"):
            cmd.append("-w")
        if cfg.get("pseudo"):
            cmd.append("-s")
        if cfg.get("no_scripts"):
            cmd.append("--no-scripts")

        if cfg.get("dry_run"):
            cmd.append("--dry-run")

        # 添加文件
        cmd.extend(self.current_files)

        return cmd

    def on_batch_done(self, success, message, log_file):
        self.spinner.stop()
        l = LANGS[self.current_lang]

        if not success:
            self.stack.set_visible_child_name("main")
            self.is_converting = False
            self.show_error_dialog(message)
            return

        # 检查是否需要安装
        zst_files_after = self.get_zst_files(self.work_dir)
        new_files = zst_files_after - self.zst_files_before

        if self.config.get("auto_install", False) and new_files and not self.config.get("dry_run"):
            self.loading_label.set_text(l["installing"])
            threading.Thread(target=self.run_install_thread,
                             args=(sorted(new_files),), daemon=True).start()
        else:
            self.finish_all_tasks(message, log_file)

    def run_install_thread(self, pkg_files):
        try:
            # 单个包直接用 pacman -U; 多包一次事务
            pkg_paths = [os.path.join(self.work_dir, f) for f in pkg_files]
            if len(pkg_paths) == 1:
                cmd = ["pkexec", "pacman", "-U", "--noconfirm", pkg_paths[0]]
            else:
                cmd = ["pkexec", "pacman", "-U", "--noconfirm"] + pkg_paths
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
            success = (proc.returncode == 0)
            msg = ""
            if success:
                msg = LANGS[self.current_lang]["install_success"]
            else:
                msg = (proc.stderr or proc.stdout or "Installation failed").strip()[:500]
            GLib.idle_add(self.on_install_done, success, msg, pkg_files)
        except Exception as e:
            GLib.idle_add(self.on_install_done, False, str(e), pkg_files)

    def on_install_done(self, success, message, pkg_files):
        if success:
            msg = message
            if self.config.get("delete_source") and not self.config.get("dry_run"):
                try:
                    for f in self.current_files:
                        if os.path.exists(f):
                            os.remove(f)
                    msg += LANGS[self.current_lang]["deleted_msg"]
                except Exception:
                    pass
            self.finish_all_tasks(msg, None)
        else:
            self.finish_all_tasks(LANGS[self.current_lang]["install_err"], None)

    def finish_all_tasks(self, message, log_file):
        self.stack.set_visible_child_name("main")
        self.loading_label.set_text(LANGS[self.current_lang]["loading"])
        self.is_converting = False
        self.current_files = []

        self.show_toast(message)

        # 自动关闭
        if self.config.get("always_close", False) or (
                self.opened_from_file and self.config.get("auto_close", False)):
            GLib.timeout_add(500, self.get_application().quit)

    def show_toast(self, text):
        toast = Adw.Toast.new(text)
        toast.set_timeout(3)
        self.toast_overlay.add_toast(toast)

    def show_error_dialog(self, text):
        dialog = Adw.MessageDialog.new(self, LANGS[self.current_lang]["dialog_title"],
                                       text[:500])
        dialog.add_response("ok", "OK")
        dialog.connect("response", lambda d, res: d.close())
        dialog.present()

class AlltapApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_activate(self):
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.PREFER_DARK)
        AlltapWindow(application=self).present()

def main():
    app = AlltapApp()
    app.run(None)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        input("Error occurred, press Enter to close...")
