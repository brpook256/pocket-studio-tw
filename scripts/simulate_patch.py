#!/usr/bin/env python3
"""Simulate scripts/patch-upstream.ps1's UI increment against a snapshot.

Copies only the upstream files the manifest touches into a temp tree,
applies overlay copies + replacements with the same semantics as the
PowerShell script (newline-insensitive, idempotent, missing anchor is an
error), then re-applies to prove idempotence and once more on a CRLF
variant. Also checks the MSVC anchor still exists in the snapshot.

Usage: python3 scripts/simulate_patch.py [upstream_snapshot_dir]
Default snapshot: ~/workspace/dji-pocket3/Pocket-Monitor
"""
import json
import pathlib
import shutil
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
SNAPSHOT = pathlib.Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else (
    pathlib.Path.home() / "workspace/dji-pocket3/Pocket-Monitor"
)
MANIFEST = REPO / "overlay/pocket-studio/ui/replacements.json"

MSVC_OLD = (
    "$msvcRoot = Get-ChildItem 'C:\\Program Files (x86)\\Microsoft Visual Studio\\2022\\"
    "BuildTools\\VC\\Tools\\MSVC' -Directory |\n"
    "    Sort-Object Name -Descending | Select-Object -First 1\n"
)


def apply_manifest(root: pathlib.Path, manifest: dict) -> tuple[int, int]:
    for copy in manifest["copies"]:
        src = REPO / copy["from"]
        dst = root / copy["to"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    texts: dict[str, str] = {}
    applied = skipped = 0
    for r in manifest["replacements"]:
        rel = r["file"]
        if rel not in texts:
            texts[rel] = (root / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
        old = r["old"].replace("\r\n", "\n")
        new = r["new"].replace("\r\n", "\n")
        # Insertion patches keep the anchor inside new: check new first
        # for those only, or they would re-apply on every run.
        if r.get("insert") and new in texts[rel]:
            skipped += 1
        elif old in texts[rel]:
            texts[rel] = texts[rel].replace(old, new)
            applied += 1
        elif new in texts[rel]:
            skipped += 1
        else:
            raise SystemExit(f"ANCHOR MISSING in {rel}: {old[:80]!r}")
    for rel, text in texts.items():
        (root / rel).write_text(text, encoding="utf-8")
    return applied, skipped


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = sorted({r["file"] for r in manifest["replacements"]})
    print(f"manifest: {len(manifest['replacements'])} replacements, "
          f"{len(manifest['copies'])} copies, {len(files)} upstream files")

    build_script = (SNAPSHOT / "Apps/Desktop/build-tauri-release.ps1").read_text(
        encoding="utf-8").replace("\r\n", "\n")
    assert MSVC_OLD in build_script, "MSVC anchor missing from snapshot"
    print("MSVC anchor: present")

    with tempfile.TemporaryDirectory(prefix="pocket-ui-patch-") as tmp:
        root = pathlib.Path(tmp)
        for rel in files:
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SNAPSHOT / rel, dst)

        applied, skipped = apply_manifest(root, manifest)
        print(f"first apply: {applied} applied, {skipped} already present")
        assert applied == len(manifest["replacements"]) and skipped == 0

        applied2, skipped2 = apply_manifest(root, manifest)
        print(f"second apply (idempotence): {applied2} applied, {skipped2} already present")
        assert applied2 == 0 and skipped2 == len(manifest["replacements"])

        # CRLF variant: re-copy files with CRLF endings, apply again. The
        # Rust connect files are included: their anchors must survive a
        # CRLF checkout exactly like the UI files.
        rel = "Apps/Mobile/src/features/pairing/CamerasScreen.tsx"
        crlf_files = [
            rel,
            "Apps/Desktop/crates/pm-desktop/src/station.rs",
            "Apps/Desktop/crates/pm-desktop/src/connect.rs",
            "Apps/Desktop/crates/pm-controller/src/link.rs",
            # Run #36 white-window fix anchors must survive CRLF too.
            "Apps/Desktop/crates/pm-desktop/src/glass.rs",
            "Apps/Desktop/crates/pm-desktop/src/picture.rs",
            "Apps/Desktop/crates/pm-desktop/src/main.rs",
            "Apps/Desktop/crates/pm-surface/src/lib.rs",
            # Run #37 anchors must survive CRLF too.
            "Apps/Desktop/crates/opc-render/src/present.rs",
            "Apps/Desktop/crates/opc-render/src/renderer.rs",
            "Apps/Desktop/crates/pm-desktop/src/prefs.rs",
            "Apps/Mobile/src/features/settings/desktop/DesktopSettings.tsx",
            "Apps/Mobile/src/features/picture/desktop/DesktopPictureHole.tsx",
            # Run #38 anchors must survive CRLF too.
            "Apps/Desktop/crates/pm-desktop/build.rs",
            "Apps/Desktop/crates/pm-desktop/capabilities/default.json",
            "Apps/Desktop/crates/pm-desktop/tauri.conf.json",
            "Apps/Desktop/crates/pm-desktop/src/diagnostics.rs",
            "Apps/Desktop/crates/pm-desktop/src/launch.rs",
            "Apps/Desktop/crates/opc-camera/src/station.rs",
            "Apps/Mobile/src/app/_layout.tsx",
            "Apps/Mobile/src/features/live/LiveScreen.tsx",
            # Station Wi-Fi decision anchors must survive CRLF too.
            "Apps/Mobile/src/camera/desktop/homeWifi.ts",
            "Apps/Mobile/src/features/pairing/PairScreen.tsx",
            "Apps/Mobile/src/features/pairing/SetupFlow.tsx",
            "Apps/Mobile/src/features/pairing/desktop/DesktopPairExtras.tsx",
            # Auto-reconnect anchors must survive CRLF too.
            "Apps/Desktop/crates/opc-camera/src/session.rs",
            "Apps/Desktop/crates/opc-camera/src/sequence.rs",
            "Apps/Desktop/crates/opc-camera/src/lan.rs",
            "Apps/Desktop/crates/pm-controller/src/homewifi.rs",
            "Apps/Desktop/crates/pm-desktop/src/camera.rs",
            "Apps/Mobile/src/camera/desktop/DesktopCameraSession.ts",
            "Apps/Mobile/src/camera/desktop/connect.ts",
            "Apps/Mobile/src/features/live/chrome/SessionRecoveryOverlay.tsx",
            "Apps/Mobile/src/features/pairing/ConnectScreen.tsx",
            # Album diagnostic anchors must survive CRLF too.
            "Apps/Desktop/crates/pm-desktop/src/media.rs",
            "Apps/Desktop/crates/opc-media/src/http.rs",
            "Apps/Mobile/src/features/media/MediaLibraryScreen.tsx",
            "Apps/Mobile/src/features/media/desktop/useDesktopMediaSync.ts",
            "Apps/Mobile/src/features/live/layout/fieldMonitorLayout.ts",
            "Apps/Mobile/src/features/live/layout/fieldMonitorLayout.test.ts",
            "Apps/Desktop/crates/opc-media/src/resume.rs",
            "Apps/Mobile/src/features/live/status/LiveStatusChrome.tsx",
            "Apps/Mobile/src/features/live/status/LiveTelemetry.tsx",
            "Apps/Desktop/crates/pm-controller/src/state.rs",
            # WB highlight / multiview / general zh-TW / PTZ tilt anchors
            # must survive CRLF too.
            "Apps/Mobile/src/features/live/capture/CaptureSheetHost.tsx",
            "Apps/Mobile/src/features/live/capture/CameraSettingsSheet.tsx",
            "Apps/Mobile/src/features/live/format.ts",
            "Apps/Mobile/src/features/multiview/MultiviewScreen.tsx",
            "Apps/Mobile/src/features/multiview/MultiviewSheets.tsx",
            "Apps/Mobile/src/features/multiview/MultiviewTile.tsx",
            "Apps/Mobile/src/features/multiview/FocusedControls.tsx",
            "Apps/Mobile/src/core/multicam/stageJournal.ts",
            "Apps/Mobile/src/features/live/layout/LayoutsPanel.tsx",
            "Apps/Mobile/src/features/live/layout/LayoutEditor.tsx",
            "Apps/Desktop/crates/pm-controller/src/moves.rs",
            "Apps/Desktop/crates/pm-controller/src/input.rs",
        ]
        for crlf_rel in crlf_files:
            crlf = (SNAPSHOT / crlf_rel).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            (root / crlf_rel).write_bytes(crlf)
        applied3, _ = apply_manifest(root, manifest)
        print(f"CRLF re-apply of {len(crlf_files)} files: {applied3} replacements applied")
        assert applied3 > 0

        home = (root / rel).read_text(encoding="utf-8")
        for needle in ("OneClickHero", "oneClickCamera?.name",
                       "camera.path.kind !== 'softap'", "已儲存相機", "尚無相機"):
            assert needle in home, f"home missing {needle}"
        assert "sorted[0]" not in home.split("<OneClickHero")[1].split("/>")[0], \
            "hero must not open the most recent saved camera regardless of path kind"
        hero = (root / "Apps/Mobile/src/features/pairing/OneClickHero.tsx").read_text(encoding="utf-8")
        for needle in ("export function OneClickHero", "連線", "開啟監看", "配對相機",
                       "已登記相機 → 直接連線 → 開啟監看（找不到才藍牙喚醒）", "先直接連線，找不到才用藍牙喚醒"):
            assert needle in hero, f"hero missing {needle}"
        assert "加入相機 Wi-Fi" not in hero and "加入相機 Wi-Fi" not in home
        copy = (root / "Apps/Mobile/src/features/pairing/copy.ts").read_text(encoding="utf-8")
        assert "setupOrder: SetupKind[] = ['station', 'hotspot', 'softap']" in copy, \
            "setup must offer station/hotspot first, camera Wi-Fi as explicit choice"
        assert "連接相機 Wi-Fi" in copy and "相簿縮圖/播放/下載" in copy
        backend = (root / "Apps/Desktop/crates/pm-desktop/src/connect.rs").read_text(encoding="utf-8")
        assert "不會讓電腦加入相機的 Wi-Fi" not in backend, \
            "camera Wi-Fi join must be unblocked for album access"
        assert "pub fn join_camera_wifi" in backend and "pub fn join_saved_camera_wifi" in backend
        # Already on the camera SSID (joined in Windows first): skip profile
        # creation and open 192.168.2.1 directly; add-profile failure with a
        # saved profile must not refuse the connection (Run #57 screenshot).
        assert backend.count("already_on_camera_wifi(ssid)") >= 3, \
            "camera Wi-Fi join must detect already-joined PC and skip netsh profile creation"
        assert "Windows could not save the camera Wi-Fi profile" not in backend
        album = (root / "Apps/Mobile/src/features/media/MediaLibraryScreen.tsx").read_text(encoding="utf-8")
        assert "縮圖、播放與下載需要相機開啟媒體服務" in album
        brand = (root / "Apps/Mobile/src/features/startup/brand.ts").read_text(encoding="utf-8")
        assert "Pocket Studio TW" in brand
        # Increment 2: discovery, Wi-Fi picker, picture host, zh-TW depth.
        station = (root / "Apps/Desktop/crates/pm-desktop/src/station.rs").read_text(encoding="utf-8")
        for needle in ("arp_candidates", "probe_identities", "wifi_picker_data",
                       "networks_from_netsh", "相機已連上 Wi-Fi"):
            assert needle in station, f"station.rs missing {needle}"
        lan = (root / "Apps/Desktop/crates/opc-camera/src/lan.rs").read_text(encoding="utf-8")
        assert "pub fn probe_identities" in lan and "pub fn session_opens" in lan
        homewifi = (root / "Apps/Desktop/crates/pm-controller/src/homewifi.rs").read_text(encoding="utf-8")
        assert "192, 168, 137, 1" in homewifi, "hotspot host adapter must be searched"
        assert 'starts_with("IPv4 Address")' not in homewifi, "ipconfig parsing must not match English labels"
        surface = (root / "Apps/Desktop/crates/pm-surface/src/lib.rs").read_text(encoding="utf-8")
        assert "_ if cfg!(windows) => Self::TopLevel" not in surface, "Windows picture host must not default to top-level (Run #37 AMD white monitor)"
        picker = (root / "Apps/Mobile/src/features/pairing/WifiPicker.tsx").read_text(encoding="utf-8")
        assert "station_wifi_scan" in picker and "附近的 Wi-Fi" in picker
        setup = (root / "Apps/Mobile/src/features/pairing/SetupFlow.tsx").read_text(encoding="utf-8")
        assert "<WifiPicker" in setup and "手動輸入名稱" in setup and "已加入 ·" in setup
        hole = (root / "Apps/Mobile/src/features/picture/desktop/DesktopPictureHole.tsx").read_text(encoding="utf-8")
        assert "picture://error" in hole and "監看畫面引擎失敗" in hole
        pair = (root / "Apps/Mobile/src/features/pairing/PairScreen.tsx").read_text(encoding="utf-8")
        assert "配對相機" in pair and "Pair a camera" not in pair
        extras = (root / "Apps/Mobile/src/features/pairing/desktop/DesktopPairExtras.tsx").read_text(encoding="utf-8")
        assert "回到相機 Wi-Fi" in extras and ">忘記</Text>" in extras
        # Any-PC startup: MFCreateVirtualCamera (Win11 22H2+) must be
        # runtime-resolved, never hard-imported, or Windows 10 refuses to
        # start the exe at all. WebView2-missing guidance is zh-TW.
        win = (root / "Apps/Desktop/crates/opc-vcam/src/win.rs").read_text(encoding="utf-8")
        assert "MFCreateVirtualCamera," not in win, "hard import of MFCreateVirtualCamera remains"
        assert 'GetProcAddress(module, s!("MFCreateVirtualCamera"))' in win
        assert "虛擬相機需要 Windows 11 22H2 以上" in win
        inst = (root / "Apps/Desktop/crates/opc-vcam/src/install.rs").read_text(encoding="utf-8")
        assert "這台電腦不支援；監看與相機控制不受影響" in inst
        launch = (root / "Apps/Desktop/crates/pm-desktop/src/launch.rs").read_text(encoding="utf-8")
        assert "缺少 Microsoft Edge WebView2 Runtime" in launch
        assert "Pocket Monitor needs the Microsoft Edge WebView2 Runtime" not in launch
        # Run #34 single-flight: one connect activity owns the camera.
        # Manual connects preempt saved-home discovery; duplicates are
        # refused in zh-TW; one BLE listener; log lines cannot interleave;
        # identity exchanges log command ids and recover late replies.
        for needle in ("ALREADY_CONNECTING", "相機正在連線中，請稍候，不要重複按連線。",
                       "pub fn acquire_manual", "pub fn acquire_discovery",
                       "discovery superseded by a manual connect",
                       "ble exchange: request cmd=", "ble exchange: timeout cmd=",
                       "recovered identity reply cmd=07/07",
                       "provision attempt {attempt}/5"):
            assert needle in station, f"station.rs missing {needle}"
        assert station.count("if superseded(round)") >= 6, \
            "discovery must checkpoint between probe stages"
        for needle in ('acquire_manual("station_join")', 'acquire_manual("ble_pair")',
                       'acquire_manual("station_reset")',
                       'acquire_manual("camera_open station")',
                       "error == station::ALREADY_CONNECTING",
                       "fn stop_listener", "listener_generation",
                       "stale notification listener",
                       "closing the previous BLE session first"):
            assert needle in backend, f"connect.rs missing {needle}"
        link = (root / "Apps/Desktop/crates/pm-controller/src/link.rs").read_text(encoding="utf-8")
        assert "static LOG_LOCK" in link and "file.write_all(line.as_bytes())" in link, \
            "log writes must be one write_all under a process-wide lock"
        assert 'writeln!(file, "link:' not in link, \
            "link log must go through the locked log_line"
        print("content checks: hero, zh home, album banner, brand, discovery, picker, picture OK")
        print("content checks: Win10 startup (no MFCreateVirtualCamera hard import), zh WebView2 OK")
        print("content checks: single-flight gate, BLE listener ownership, log lock, identity cmd logging OK")
        # Run #36 white window: Mica (designed for the slid child HWND)
        # must stay off on Windows in TopLevel host mode, the picture
        # inset must be forced to 0, and layout/resize/watchdog logging
        # must exist so a dead web UI is distinguishable from a missing
        # hole. The child host (opt-in) gets a black brush and re-asserts
        # HWND_BOTTOM so it can never cover WebView2.
        glass = (root / "Apps/Desktop/crates/pm-desktop/src/glass.rs").read_text(encoding="utf-8")
        for needle in ("pub fn mica_enabled", "PM_ENABLE_MICA",
                       'cfg!(windows) && !mica_enabled()',
                       "let want_mica = request.on && super::mica_enabled();",
                       "mica disabled on Windows (Pocket Studio TW), picture inset 0 px",
                       "caps material="):
            assert needle in glass, f"glass.rs missing {needle}"
        assert "if request.on {\n                    // Safety: the live top-level" not in glass, \
            "material() must not apply Mica on request alone"
        picture = (root / "Apps/Desktop/crates/pm-desktop/src/picture.rs").read_text(encoding="utf-8")
        for needle in ("layout hole css=", "layout hole=none",
                       "watchdog: on /live, decoded video presenting but no picture hole for 6s",
                       "hole_missing_since", "介面未回應"):
            assert needle in picture, f"picture.rs missing {needle}"
        main = (root / "Apps/Desktop/crates/pm-desktop/src/main.rs").read_text(encoding="utf-8")
        for needle in ("layout request rect=", "resized {}x{} maximised="):
            assert needle in main, f"main.rs missing {needle}"
        assert "BLACK_BRUSH" in surface and "leading_inset: std::sync::atomic::AtomicU32" in surface
        assert surface.count("HWND_BOTTOM") >= 3, \
            "child picture HWND must re-assert HWND_BOTTOM on attach/resize/inset"
        assert "SWP_NOZORDER" not in surface, "stale z-order trust must be gone"
        assert "WS_CHILD | WS_CLIPSIBLINGS" not in surface and "WS_CHILD, WS_CLIPSIBLINGS" not in surface, "WebView2 sibling would clip picture child to nothing (Run47 transparent)"
        print("content checks: mica off on Windows, inset 0, layout/resize/watchdog log, black child brush + HWND_BOTTOM OK")

        # Run #37: AMD white monitor + reset defaults. Windows defaults to
        # the child HWND below WebView2 (TopLevel opt-in only), FIFO present
        # on Windows, composite alpha OPAQUE > PRE_MULTIPLIED > INHERIT,
        # swapchain diagnostics in the log, hole invoke retries after a
        # failure, and Settings gains 還原預設設定 keeping pairing/Wi-Fi.
        assert 'Ok("toplevel") | Ok("b") | Ok("B") => Self::TopLevel' in surface
        assert "Run #37" in surface and "PM_PICTURE_HOST=toplevel" in surface
        present = (root / "Apps/Desktop/crates/opc-render/src/present.rs").read_text(encoding="utf-8")
        assert "if cfg!(windows)" in present and "return vk::PresentModeKHR::FIFO;" in present
        assert present.index("CompositeAlphaFlagsKHR::OPAQUE") < present.index("CompositeAlphaFlagsKHR::PRE_MULTIPLIED") < present.rindex("CompositeAlphaFlagsKHR::INHERIT")
        assert ".composite_alpha(composite_alpha)" in present and ".present_mode(present_mode)" in present
        assert "pub fn info(&self) -> String" in present
        renderer = (root / "Apps/Desktop/crates/opc-render/src/renderer.rs").read_text(encoding="utf-8")
        assert "pub fn swapchain_info(&self) -> String" in renderer
        assert "swapchain {}" in picture and "renderer.swapchain_info()" in picture
        hole37 = (root / "Apps/Mobile/src/features/picture/desktop/DesktopPictureHole.tsx").read_text(encoding="utf-8")
        assert "last = '';" in hole37 and "visibilitychange" in hole37
        prefs = (root / "Apps/Desktop/crates/pm-desktop/src/prefs.rs").read_text(encoding="utf-8")
        assert "pub fn prefs_reset_defaults()" in prefs and "pairing and home Wi-Fi kept" in prefs
        assert "prefs::prefs_reset_defaults," in main
        dsettings = (root / "Apps/Mobile/src/features/settings/desktop/DesktopSettings.tsx").read_text(encoding="utf-8")
        for needle in ("還原預設設定", "相機配對與已儲存的家用 Wi-Fi 不會被刪除",
                       "prefs_reset_defaults", "pm.savedCameras.v1", "window.location.reload()",
                       "desktop.resetDefaults"):
            assert needle in dsettings, f"DesktopSettings missing {needle}"
        print("content checks: Run37 child host, FIFO, alpha order, swapchain log, hole retry, reset defaults OK")

        # Run #38 (log 4510da4c: Child/FIFO/OPAQUE/mica off, UI
        # connected, hole never reported, watchdog): the hole effect
        # must not capture ref once and return silently; the child HWND
        # starts hidden 1x1 and shows only after a reported layout;
        # WebView2 gets a transparent default background; and every
        # handler command must have ACL (prefs_reset_defaults and
        # station_wifi_scan had none, so their invokes were denied).
        hole38 = (root / "Apps/Mobile/src/features/picture/desktop/DesktopPictureHole.tsx").read_text(encoding="utf-8")
        for needle in ("node missing at effect tick, retrying on poll",
                       "diagnostics_log",
                       "picture_layout invoke rejected",
                       "picture_set_effects invoke rejected",
                       "const poll = setInterval(send, 500);",
                       "observer?.observe(node)"):
            assert needle in hole38, f"DesktopPictureHole missing {needle}"
        assert "useEffect(() => {\n    const node = ref.current" not in hole38, \
            "hole effect must not capture ref once and early-return"
        assert hole38.count("ref.current as unknown as HTMLElement") >= 2, \
            "hole send must re-query ref.current every tick"
        main38 = (root / "Apps/Desktop/crates/pm-desktop/src/main.rs").read_text(encoding="utf-8")
        for needle in ("picture_set_effects #{call} received (DesktopPictureHole mounted)",
                       "host.set_picture_visible(true);",
                       "host.set_picture_visible(false);",
                       "diagnostics::diagnostics_log,",
                       "launch::set_webview2_transparent_background();"):
            assert needle in main38, f"main.rs missing {needle}"
        assert main38.index("set_webview2_transparent_background();") < main38.index("tauri::Builder::default()"), \
            "WebView2 background env must be set before Builder"
        diag = (root / "Apps/Desktop/crates/pm-desktop/src/diagnostics.rs").read_text(encoding="utf-8")
        assert "pub fn diagnostics_log(message: String)" in diag
        launch38 = (root / "Apps/Desktop/crates/pm-desktop/src/launch.rs").read_text(encoding="utf-8")
        assert 'set_var("WEBVIEW2_DEFAULT_BACKGROUND_COLOR", "00000000")' in launch38
        assert "WEBVIEW2_DEFAULT_BACKGROUND_COLOR=00000000" in launch38
        conf = json.loads((root / "Apps/Desktop/crates/pm-desktop/tauri.conf.json").read_text(encoding="utf-8"))
        window = conf["app"]["windows"][0]
        assert window["backgroundColor"] == "#00000000", window
        assert "--disable-gpu-compositing" not in window["additionalBrowserArgs"], window
        surface38 = (root / "Apps/Desktop/crates/pm-surface/src/lib.rs").read_text(encoding="utf-8")
        for needle in ("SWP_HIDEWINDOW", "SWP_SHOWWINDOW", "SWP_ASYNCWINDOWPOS",
                       "GetLastError", "pub fn set_visible",
                       "create the child hidden at"):
            assert needle in surface38, f"pm-surface missing {needle}"
        assert "WS_VISIBLE" not in surface38, "child HWND must not be created visible"
        assert "SetWindowPos failed" in surface38, "SetWindowPos must be checked"
        picture38 = (root / "Apps/Desktop/crates/pm-desktop/src/picture.rs").read_text(encoding="utf-8")
        for needle in ("shown after layout (child HWND full client area, HWND_BOTTOM)",
                       "hidden (child HWND 1x1)",
                       "SetWindowPos failed",
                       "host.set_picture_visible(false);"):
            assert needle in picture38, f"picture.rs missing {needle}"
        # ACL parity: handler == build.rs APP_COMMANDS == capabilities,
        # and the three copied autogenerated permission files exist.
        import re as _re
        handler = main38.split("generate_handler![")[1].split("])")[0]
        handler_cmds = [c.strip().split("::")[-1].strip(",")
                        for c in handler.splitlines()
                        if c.strip() and not c.strip().startswith("//")]
        build_rs = (root / "Apps/Desktop/crates/pm-desktop/build.rs").read_text(encoding="utf-8")
        app_cmds = _re.findall(r'"([a-z_]+)",', build_rs.split("APP_COMMANDS")[1].split("];")[0])
        assert sorted(handler_cmds) == sorted(app_cmds), \
            f"ACL drift handler vs build.rs: {sorted(set(handler_cmds) ^ set(app_cmds))}"
        caps = json.loads((root / "Apps/Desktop/crates/pm-desktop/capabilities/default.json").read_text(encoding="utf-8"))
        for cmd in app_cmds:
            assert "allow-" + cmd.replace("_", "-") in caps["permissions"], \
                f"capabilities missing allow for {cmd}"
        for cmd in ("prefs_reset_defaults", "diagnostics_log", "station_wifi_scan",
                    "station_open_location_settings", "station_forget_network"):
            perm = (root / f"Apps/Desktop/crates/pm-desktop/permissions/autogenerated/{cmd}.toml").read_text(encoding="utf-8")
            assert f'identifier = "allow-{cmd.replace("_", "-")}"' in perm
            assert f'commands.allow = ["{cmd}"]' in perm
        print("content checks: Run38 hole re-query/retry/backend log, hidden 1x1 child show/hide, WebView2 transparent bg + GPU compositing restored, ACL parity OK")

        # BLE identity (log 196becf6, other PC): session reply 07/45 ok,
        # identity 07/07 seq 0x8102 never answered across 3 reconnects,
        # telemetry only. Identity must resend, accept flag variants,
        # and provisioning must proceed without identity to role/join
        # (LAN search accepts the one camera; remember_found asks it).
        cam_station = (root / "Apps/Desktop/crates/opc-camera/src/station.rs").read_text(encoding="utf-8")
        for needle in ("IdentityUnavailable", "identity_unavailable: bool",
                       "an_unanswered_identity_proceeds_to_the_join_without_it"):
            assert needle in cam_station, f"opc-camera station.rs missing {needle}"
        desk_station = (root / "Apps/Desktop/crates/pm-desktop/src/station.rs").read_text(encoding="utf-8")
        for needle in ("resending request cmd={cmd_set:02x}/{cmd_id:02x}",
                       "identity unavailable over Bluetooth; proceeding to role/join without it",
                       "StationInput::IdentityUnavailable",
                       "timeout.min(Duration::from_secs(6))"):
            assert needle in desk_station, f"pm-desktop station.rs missing {needle}"
        connect38 = (root / "Apps/Desktop/crates/pm-desktop/src/connect.rs").read_text(encoding="utf-8")
        assert "locked.drain(..512)" in connect38, "telemetry queue must be capped"
        print("content checks: BLE identity resend/variant/proceed-without-identity, telemetry cap OK")
        # Wi-Fi nearby scan (Run #40 screenshot: current+saved only):
        # netsh only reads the cache and Win11 gates scan results behind
        # location consent keyed by exe path. Must trigger a real
        # WlanScan via wlanapi, log consent + rc + counts, decode netsh
        # OEM codepage, and offer the location-settings button.
        for needle in ("WlanScan", "WlanGetAvailableNetworkList",
                       "location consent global=", "decode_console",
                       "open_location_settings", "not current/saved"):
            assert needle in desk_station, f"station.rs missing {needle}"
        picker40 = (root / "Apps/Mobile/src/features/pairing/WifiPicker.tsx").read_text(encoding="utf-8")
        for needle in ("station_open_location_settings", "開啟位置設定", "允許桌面應用程式存取你的位置"):
            assert needle in picker40, f"WifiPicker missing {needle}"
        print("content checks: wlanapi real scan, location consent log, OEM decode, settings button OK")
        for needle in ("resending every 4s until the camera answers",
                       "resent wake + pairing PIN",
                       "waking access point and asking again",
                       "01=known client, 02=approval on body"):
            assert needle in desk_station, f"station.rs missing {needle}"
        print("content checks: BLE PIN resend, session value log, wake-AP identity retry OK")

        # Run #44 (log 638174e3: UI connected, decoded 30fps, hole never
        # reported, white): native boot diag independent of bundle,
        # frontend route/mount/error heartbeat, WebView2 version log,
        # staged watchdog (DOM snapshot -> reload once -> native picture
        # above WebView2), GPU compositing restored.
        diag44 = (root / "Apps/Desktop/crates/pm-desktop/src/diagnostics.rs").read_text(encoding="utf-8")
        for needle in ("FRONTEND_BOOT_SCRIPT", "frontend boot-diag", "resource-error",
                       "unhandled-rejection", "start_frontend_boot_watchdog",
                       "frontend_route()", "note_frontend_message"):
            assert needle in diag44, f"diagnostics.rs missing {needle}"
        layout44 = (root / "Apps/Mobile/src/app/_layout.tsx").read_text(encoding="utf-8")
        for needle in ("FrontendErrorBoundary", "frontend react-error", "frontend route=", "介面發生錯誤"):
            assert needle in layout44, f"_layout missing {needle}"
        live44 = (root / "Apps/Mobile/src/features/live/LiveScreen.tsx").read_text(encoding="utf-8")
        assert "frontend live-screen mounted" in live44
        assert "frontend picture-hole mounted" in hole38
        launch44 = (root / "Apps/Desktop/crates/pm-desktop/src/launch.rs").read_text(encoding="utf-8")
        assert "WebView2 runtime version=" in launch44 and "Option<String>" in launch44
        picture44 = (root / "Apps/Desktop/crates/pm-desktop/src/picture.rs").read_text(encoding="utf-8")
        for needle in ("eval_frontend_diag", "location.reload()", "set_picture_fallback(true)",
                       "frontend_route == \"/live\"", "原生監看"):
            assert needle in picture44, f"picture.rs missing {needle}"
        surface44 = (root / "Apps/Desktop/crates/pm-surface/src/lib.rs").read_text(encoding="utf-8")
        for needle in ("set_fallback_above", "HWND_TOP", "fallback_above"):
            assert needle in surface44, f"pm-surface missing {needle}"
        print("content checks: Run44 frontend boot diag, error boundary, staged watchdog, native fallback OK")

        # Station Wi-Fi decision: PC current Wi-Fi wins over a saved
        # network that differs / is out of scan range; saved rows the
        # scan did not see are 目前不在範圍 and never auto-selected
        # (stale selection replaced by current or cleared, manual picks
        # kept); unknown current-network password prompts in the setup
        # flow instead of silently using the stale saved password;
        # picker forget removes Windows profile + app saved records
        # after zh-TW confirm, with ACL parity. Decision logs carry
        # booleans/source only, never SSIDs or passwords. The Run44/45
        # white-monitor fallback above is untouched by this change.
        for needle in ("pub in_range: Option<bool>", "pub app_saved: bool",
                       "pub secured: Option<bool>", "entry.add(608)",
                       "app_saved_ssids", "station Wi-Fi decision:",
                       "prefer_pc_current=", "password_prompt_required=",
                       "pub fn forget_network", "pub struct ForgottenNetwork",
                       '"wlan", "delete", "profile"',
                       "pub fn network_secured",
                       "這是電腦目前連線的 Wi-Fi，請先切換到其他 Wi-Fi"):
            assert needle in desk_station, f"station.rs missing {needle}"
        decision_log = desk_station.split('"station Wi-Fi decision:')[1].split('"')[0]
        assert "ssid" not in decision_log and "password" not in decision_log.replace(
            "password_prompt_required", ""), \
            "decision log format must not carry SSIDs or passwords"
        for needle in ("pub async fn station_forget_network",
                       "station join decision:", "password_source=",
                       "station join password check:",
                       "station::network_secured(&ssid)",
                       "這個 Wi-Fi 沒有已儲存的密碼，請回到設定頁輸入",
                       "這個 Wi-Fi 需要密碼，而且沒有已儲存的密碼可用"):
            assert needle in connect38, f"connect.rs missing {needle}"
        picker_wifi = (root / "Apps/Mobile/src/features/pairing/WifiPicker.tsx").read_text(encoding="utf-8")
        for needle in ("目前不在範圍", "staleSaved", "manualRef", "autoSelect",
                       "station_forget_network", "忘記這個網路", "忘記這個 Wi-Fi？",
                       "ConfirmDialog", "已自動改用電腦目前連線的 Wi-Fi",
                       "不會使用舊的已儲存密碼"):
            assert needle in picker_wifi, f"WifiPicker missing {needle}"
        home_wifi = (root / "Apps/Mobile/src/camera/desktop/homeWifi.ts").read_text(encoding="utf-8")
        for needle in ("stationPrefillDecision", "applyStationPrefill",
                       "savedDiffersFromCurrent", "passwordPromptRequired"):
            assert needle in home_wifi, f"homeWifi.ts missing {needle}"
        extras_wifi = (root / "Apps/Mobile/src/features/pairing/desktop/DesktopPairExtras.tsx").read_text(encoding="utf-8")
        for needle in ("applyStationPrefill", "station setup decision source=",
                       "saved_differs_from_current="):
            assert needle in extras_wifi, f"DesktopPairExtras missing {needle}"
        pair_wifi = (root / "Apps/Mobile/src/features/pairing/PairScreen.tsx").read_text(encoding="utf-8")
        assert "setDraft({ ssid: '', password: '' })" in pair_wifi
        assert "setDraft({ ssid: home.ssid" not in pair_wifi, \
            "find page must not pre-load the stale saved network"
        assert "請輸入這個 Wi-Fi 的密碼" in pair_wifi
        setup_wifi = (root / "Apps/Mobile/src/features/pairing/SetupFlow.tsx").read_text(encoding="utf-8")
        assert "開放網路才可留空" in setup_wifi
        print("content checks: station Wi-Fi decision (PC current wins, 目前不在範圍, password prompt, forget + ACL) OK")

        gimbal = (root / "Apps/Mobile/src/features/live/gimbal/LiveGimbalControls.tsx").read_text(encoding="utf-8")
        for needle in ("export function LiveGimbalPanel", "export function BlackMarkerButton",
                       "export function useBlackMarker", "標記中", "attempt < 20", "setExposureMode(prev.mode)", "restoredNow", "sleep(1500)"):
            assert needle in gimbal, f"LiveGimbalControls missing {needle} (React #130 regression)"
        assert "const { recording, run: blackMarker } = useBlackMarker(notice);\n  const g =" in gimbal
        print("content checks: LiveGimbalPanel + BlackMarkerButton exports OK")

        # Auto-reconnect after a camera power cycle (Run48 log: decoded
        # 0, watchdog ResendEnable/ReopenDatalink, then "reconnect
        # attempt 1: session reopened" looping at the old address with
        # home/live route bounce). The attempt counter must persist
        # across handshake failures and only reset on a real open;
        # every reopen is a fresh session (fresh id/base, short poke,
        # 4 s handshake) after fully tearing the stale session down.
        link48 = (root / "Apps/Desktop/crates/pm-controller/src/link.rs").read_text(encoding="utf-8")
        for needle in ("let mut reconnect_attempt = 0u32;",
                       "reconnect_attempt = 0;",
                       "session.teardown();",
                       "stale UDP/DUML session torn down before reconnect",
                       "crate::decode::fresh_session()",
                       "connect_to_with_poke_timeout",
                       "set_handshake_deadline(4.0)",
                       "正在重新連線（第 {} 次"):
            assert needle in link48, f"link.rs missing {needle}"
        assert "session reopened" not in link48, \
            "opening a local socket must not be reported as a reopened session"
        session48 = (root / "Apps/Desktop/crates/opc-camera/src/session.rs").read_text(encoding="utf-8")
        for needle in ("pub fn teardown(&mut self)",
                       "pub fn connect_to_with_poke_timeout",
                       "pub fn set_handshake_deadline"):
            assert needle in session48, f"session.rs missing {needle}"
        # Supervisor: parallel last-IP probe + Bluetooth wake/provision,
        # PC current Wi-Fi wins over an out-of-range saved network with
        # a fast zh-TW failure, discovery gate (manual preempts),
        # generation stop, station only (never camera SoftAP).
        connect48 = (root / "Apps/Desktop/crates/pm-desktop/src/connect.rs").read_text(encoding="utf-8")
        for needle in ("pub fn auto_reconnect(app: &AppHandle, generation: u64)",
                       "parallel last-IP probe + Bluetooth wake",
                       "Job::AutoStation",
                       "station::find_camera_fast(&identity, last)",
                       'station::acquire_discovery("auto-reconnect")',
                       "已儲存的 Wi-Fi 不在目前位置",
                       "這個 Wi-Fi 目前不在範圍內",
                       "ble_address: Some(ble_address)",
                       "disconnect_for_auto_reconnect"):
            assert needle in connect48, f"connect.rs missing {needle}"
        assert "join_saved_camera_wifi" not in connect48.split("pub fn auto_reconnect")[1].split("async fn blocking")[0], \
            "auto-reconnect must never join the camera SoftAP"
        camera48 = (root / "Apps/Desktop/crates/pm-desktop/src/camera.rs").read_text(encoding="utf-8")
        for needle in ("generation: AtomicU64",
                       "pub fn disconnect_for_auto_reconnect",
                       "crate::connect::auto_reconnect(&app, generation)",
                       "畫面中斷，正在重新開啟連線…"):
            assert needle in camera48, f"camera.rs missing {needle}"
        station48 = (root / "Apps/Desktop/crates/pm-desktop/src/station.rs").read_text(encoding="utf-8")
        for needle in ("pub fn find_camera_fast",
                       "fast discovery: probing the last address",
                       "pub fn network_in_range"):
            assert needle in station48, f"station.rs missing {needle}"
        homewifi48 = (root / "Apps/Desktop/crates/pm-controller/src/homewifi.rs").read_text(encoding="utf-8")
        assert "pub ble_address: Option<String>" in homewifi48
        assert 'line.strip_prefix("ble=")' in homewifi48
        # Frontend: manual retry re-runs the full station path, saved
        # station cameras rediscover instead of the stale host, and
        # recovering opens /live instead of a duplicate connect.
        dsession = (root / "Apps/Mobile/src/camera/desktop/DesktopCameraSession.ts").read_text(encoding="utf-8")
        assert "last.target.path.kind !== 'softap'" in dsession
        dconnect = (root / "Apps/Mobile/src/camera/desktop/connect.ts").read_text(encoding="utf-8")
        assert "camera.path.ssid !== camera.path.host" in dconnect
        assert "正在你的 Wi-Fi 上快速尋找相機…" in dconnect
        overlay48 = (root / "Apps/Mobile/src/features/live/chrome/SessionRecoveryOverlay.tsx").read_text(encoding="utf-8")
        assert "自動重新連線中" in overlay48
        cameras48 = (root / "Apps/Mobile/src/features/pairing/CamerasScreen.tsx").read_text(encoding="utf-8")
        assert "liveId === camera.id || recovering ? router.push('/live')" in cameras48
        print("content checks: auto-reconnect (persistent attempt, fresh session, teardown, parallel LAN+BLE, current Wi-Fi wins, fail-fast zh, no SoftAP, no route bounce) OK")
        # Album: playback-entry wait, queued fetches, definitive
        # diagnostic (entered/in_playback/tcp80/tcp7001/http_status),
        # zh-TW status visible even when items listed.
        media50 = (root / "Apps/Desktop/crates/pm-desktop/src/media.rs").read_text(encoding="utf-8")
        for needle in ("media diag: playback_entered=", "thumb diag: entered_playback=",
                       "ask_when_ready", "pending_jobs", "相機媒體服務（TCP 80）未開啟",
                       "縮圖讀取失敗"):
            assert needle in media50, f"media.rs missing {needle}"
        http50 = (root / "Apps/Desktop/crates/opc-media/src/http.rs").read_text(encoding="utf-8")
        assert "pub fn last_http_status" in http50 and "HTTP {code}" in http50
        sync50 = (root / "Apps/Mobile/src/features/media/desktop/useDesktopMediaSync.ts").read_text(encoding="utf-8")
        assert "error: !list.listing && list.status ? list.status : null" in sync50
        print("content checks: album diagnostic (playback wait, queued fetch, tcp80/7001, http status, zh status) OK")
        assert "return-to-live: stray playback detected" in media50
        assert "return-to-live: sent exit-playback" in media50
        live50 = (root / "Apps/Mobile/src/features/live/LiveScreen.tsx").read_text(encoding="utf-8")
        assert "session.media.resumeLive()" in live50
        print("content checks: album->live exit-playback (mount, stray watchdog, logged) OK")
        # Album->live stuck bit (log bfcd4a69: exit acked, in_playback
        # stuck 24 attempts): exit + pre-album shoot-mode switch +
        # live-view enable, fresh picture ends the loop, stray watchdog
        # suppressed until the bit clears or the album reopens.
        for needle in ("Command::SetShootingMode(mode)", "last_shoot_mode",
                       "stray_suppressed", "exit acked but in_playback stuck; sent shoot-mode switch",
                       "pub fn status(&self, in_playback: bool, shooting_mode: Option<i32>)"):
            assert needle in media50, f"media.rs missing {needle}"
        resume50 = (root / "Apps/Desktop/crates/opc-media/src/resume.rs").read_text(encoding="utf-8")
        assert "exit_acknowledged && attempt >= 6" in resume50
        camera50 = (root / "Apps/Desktop/crates/pm-desktop/src/camera.rs").read_text(encoding="utf-8")
        assert "tap_status(app, status.in_playback, status.shooting_mode)" in camera50
        print("content checks: album->live shoot-mode switch + stuck-bit suppression OK")
        gimbal50 = (root / "Apps/Mobile/src/features/live/gimbal/LiveGimbalControls.tsx").read_text(encoding="utf-8")
        assert "錄影中不能使用標記，請先停止錄影" in gimbal50
        assert "await control.startRecording()" in gimbal50 and "await control.stopRecording()" in gimbal50
        assert "黑畫面標記要在錄影中按" not in gimbal50
        presets50 = (root / "Apps/Mobile/src/features/live/gimbal/GimbalPresets.tsx").read_text(encoding="utf-8")
        assert "相機未提供對焦位置讀取" in presets50
        input50 = (root / "Apps/Desktop/crates/pm-controller/src/input.rs").read_text(encoding="utf-8")
        assert "focus=not-saved (no focus position readout)" in input50
        # Black clip: full 1.5 s from the camera reporting recording;
        # exposure restore confirmed against reported mode/ISO/shutter
        # and resent until they are back (not just on a thrown SET).
        for needle in ("await sleep(1500)", "session.getState().recording.recording",
                       "const isoBack", "const shutterBack", "attempt < 20",
                       "錄 1.5 秒黑畫面"):
            assert needle in gimbal50, f"LiveGimbalControls missing {needle}"
        assert "setTimeout(res, 1000)" not in gimbal50, "black clip must record a full 1.5s"
        print("content checks: standalone 1.5s black marker, confirmed exposure restore, PTZ focus honest limit OK")
        layout50 = (root / "Apps/Mobile/src/features/live/layout/fieldMonitorLayout.ts").read_text(encoding="utf-8")
        assert "blackMarker: Rect" in layout50 and "fixed black control" in layout50
        assert "portrait Surface: controls stay in the black zone" in (root / "Apps/Mobile/src/features/live/layout/fieldMonitorLayout.test.ts").read_text(encoding="utf-8")
        print("content checks: portrait fixed control zone below picture OK")
        # Compact portrait tablet: rows + cluster share one band.
        assert "compact portrait tablet (Surface rotated)" in layout50
        assert "compact portrait tablet: rows and cluster share one band" in (root / "Apps/Mobile/src/features/live/layout/fieldMonitorLayout.test.ts").read_text(encoding="utf-8")
        print("content checks: compact portrait tablet band OK")
        # Marker button immediately left of record with a gap, both
        # orientations; portrait Fit/Fill cannot slide under it.
        assert layout50.count("blackMarker = rect(record.x - 16 - 56, midY(record) - 28, 56, 56)") == 2, \
            "black marker must sit left of record (gap 16) in portrait and landscape"
        assert "record.x - 106" in layout50, "portrait Fit/Fill must clear the marker"
        layout_test = (root / "Apps/Mobile/src/features/live/layout/fieldMonitorLayout.test.ts").read_text(encoding="utf-8")
        assert "black marker sits left of record with a gap in both orientations" in layout_test
        print("content checks: marker left of record with gap, portrait+landscape OK")
        # Fast Mimo-like connect: background BLE keepalive at app open,
        # parallel LAN probe + BLE wake for remembered camera and for
        # station_join, out-of-range saved network / missing password
        # prompt immediately, per-stage timing logs.
        connect_fast = (root / "Apps/Desktop/crates/pm-desktop/src/connect.rs").read_text(encoding="utf-8")
        for needle in ("pub fn warm_start", "keepalive: background Bluetooth scan started at app open",
                       "fn fast_saved_connect", "fast-connect t+", "prompt-current-wifi-password",
                       "fast-join t+", "prompt-password", "pm-fast-connect-lan", "pm-fast-join-lan"):
            assert needle in connect_fast, f"connect.rs missing {needle}"
        assert "fast_saved_connect(app, true)" in connect_fast, "saved open must use fast parallel connect"
        main_fast = (root / "Apps/Desktop/crates/pm-desktop/src/main.rs").read_text(encoding="utf-8")
        assert "ble_service.warm_start();" in main_fast
        pair_fast = (root / "Apps/Mobile/src/features/pairing/PairScreen.tsx").read_text(encoding="utf-8")
        assert "keptJoin || draft.password.length >= 8" in pair_fast
        print("content checks: fast connect keepalive/parallel/immediate prompt/timing OK")
        # Station connect faster: remembered-IP direct probe beside the
        # sweep in fast connect / station_join / auto-reconnect, and the
        # BLE wake raced against the LAN probe (LAN win = no BLE wait).
        # Counts include the patch-idempotence comment copy.
        for needle in ("fn race_ble_wake", "pm-fast-connect-remembered-ip",
                       "pm-fast-join-remembered-ip", "pm-auto-reconnect-remembered-ip",
                       "ble-stand-down-lan-found", "probe_remembered_ip"):
            assert connect_fast.count(needle) >= 2, f"connect.rs missing {needle} (real + comment copy)"
        station_fast = (root / "Apps/Desktop/crates/pm-desktop/src/station.rs").read_text(encoding="utf-8")
        assert "pub fn probe_remembered_ip" in station_fast
        assert "remembered IP" in station_fast and "direct probe" in station_fast
        print("content checks: remembered-IP direct probe + BLE wake race OK")
        # Pre-registration direct connect: registered camera + fixed
        # shared router tried over LAN first (remembered address +
        # discovery) for a short window; Bluetooth wake is fallback
        # only, in fast connect, station_join and auto-reconnect.
        # Camera-Wi-Fi (SoftAP) stays a user-selected option, never an
        # auto-switch from this path.
        for needle in ("DIRECT_FIRST_TIMEOUT", "fn wait_direct_first",
                       "preregistered direct-first stage=",
                       "Bluetooth wake skipped", "Bluetooth wake fallback",
                       "direct-first-found-ble-skipped",
                       "direct-first-timeout-ble-fallback",
                       "已登記相機：先直接連線，找不到才用藍牙喚醒",
                       "直接連線找不到，改用藍牙喚醒相機"):
            assert connect_fast.count(needle) >= 2, f"connect.rs missing {needle} (real + comment copy)"
        assert connect_fast.count("wait_direct_first(&lan_found") >= 3, \
            "direct-first window must guard fast connect, station_join, auto-reconnect"
        assert "(false, Some(address), Some(password))" in connect_fast
        assert "(false, Some(address), Some(ssid), Some(password))" in connect_fast
        assert "direct_found || lan_found.load" in connect_fast
        assert "正在同時用藍牙喚醒相機並在 Wi-Fi 上尋找" not in connect_fast.split(
            "patch-idempotence anchors")[1].split("*/",1)[1], \
            "live code must not claim simultaneous BLE wake anymore"
        print("content checks: preregistered direct-first LAN, BLE fallback only, zh-TW OK")
        # Charging battery: green + lightning like the camera screen,
        # only from real telemetry (known reading + charging flag);
        # unknown battery is -1/dash, never a faked 0 % or charging.
        for rel in ("Apps/Mobile/src/features/live/status/LiveStatusChrome.tsx",
                    "Apps/Mobile/src/features/live/status/LiveTelemetry.tsx"):
            text = (root / rel).read_text(encoding="utf-8")
            assert "const charging = known && power.charging" in text, rel
            assert "colors.success" in text and "BatteryCharging01Icon" in text, rel
            assert "power.charging ? colors.success" not in text, rel
        state_rs = (root / "Apps/Desktop/crates/pm-controller/src/state.rs").read_text(encoding="utf-8")
        assert "battery_percent: status.battery_percent.unwrap_or(-1)" in state_rs
        assert "charging: status.battery_percent.is_some() && status.charging" in state_rs
        print("content checks: charging battery green+lightning, no fake telemetry OK")
        # Power-cycle auto-reconnect, both modes, until success: station
        # supervisor has no round/time give-up and fail-fast keeps
        # probing; SoftAP supervisor rejoins saved camera Wi-Fi / BLE
        # wakes the AP; watchdog FullRejoin spawns it; a finishing
        # supervisor never leaves nobody retrying.
        connect_re = (root / "Apps/Desktop/crates/pm-desktop/src/connect.rs").read_text(encoding="utf-8")
        for needle in ("pub fn auto_reconnect_softap", "auto-reconnect-softap round",
                       "previous supervisor finishing; waiting to take over",
                       "continuing LAN/direct-IP probes"):
            assert connect_re.count(needle) >= 1, f"connect.rs missing {needle}"
        assert "round > 6" not in connect_re and "gave up after the retry budget" not in connect_re, \
            "station auto-reconnect must retry until success"
        camera_re = (root / "Apps/Desktop/crates/pm-desktop/src/camera.rs").read_text(encoding="utf-8")
        assert camera_re.count("auto_reconnect_softap(&app, generation)") == 2, \
            "softap supervisor must spawn on Lost and on watchdog FullRejoin"
        assert "if station && !auto_reconnect_spawned" not in camera_re
        print("content checks: power-cycle auto-reconnect both modes until success OK")
        # WB page zh-TW + highlight follows the operator's choice (the
        # body only reports auto/custom, so a derived tab stuck on 色溫).
        wb = (root / "Apps/Mobile/src/features/live/capture/CaptureSheetHost.tsx").read_text(encoding="utf-8")
        for needle in ("options={['自動', '預設', '色溫']}", "<PanelLabel>色溫</PanelLabel>",
                       "<PanelLabel>色偏 G-M</PanelLabel>", "chosenTab", "setChosenTab(i)",
                       "chosenPreset", "WB_PRESET_KELVIN"):
            assert needle in wb, f"CaptureSheetHost missing {needle}"
        for gone in ("'Preset', 'Kelvin'", ">Temperature<", "Tint G–M"):
            assert gone not in wb, f"CaptureSheetHost still has {gone}"
        fmt = (root / "Apps/Mobile/src/features/live/format.ts").read_text(encoding="utf-8")
        for needle in ("daylight: '日光'", "cloudy: '陰天'", "incandescent: '鎢絲燈'",
                       "fluorescent: '螢光燈'", "custom: '自訂'"):
            assert needle in fmt, f"format.ts missing {needle}"
        # Multiview + general settings zh-TW sweep.
        mvs = (root / "Apps/Mobile/src/features/multiview/MultiviewScreen.tsx").read_text(encoding="utf-8")
        for needle in ("尚無相機", "同一畫面最多四台。", "加入示範相機", "加入相機",
                       'caption="離開"', "caption={stage.layout === 'grid' ? '格線' : '主畫面'}",
                       "caption={stage.fill ? '填滿' : '符合畫面'}", 'caption="加入"'):
            assert needle in mvs, f"MultiviewScreen missing {needle}"
        for gone in (">No cameras<", "Up to four on one screen.", 'caption="Exit"',
                     'caption="Add"', "'Demo cameras'"):
            assert gone not in mvs, f"MultiviewScreen still has {gone}"
        general = (root / "Apps/Mobile/src/features/live/capture/CameraSettingsSheet.tsx").read_text(encoding="utf-8")
        for needle in ("label: '一般'", ">白平衡</PanelTitle>", "點按追蹤", "點按對焦",
                       "雙擊搖桿強度", "錄影倒數", "停止確認", "錄影時隱藏控制",
                       "錄影紅框", "保持螢幕亮著", "'填滿' : '符合'", 'title="手把"',
                       ">版面</PanelTitle>"):
            assert needle in general, f"CameraSettingsSheet missing {needle}"
        for gone in ("'Tap to track'", "'Confirm stop'", "'Hide controls while recording'",
                     "'Keep screen awake'", ">White balance<", ">Layouts<"):
            assert gone not in general, f"CameraSettingsSheet still has {gone}"
        layouts = (root / "Apps/Mobile/src/features/live/layout/LayoutsPanel.tsx").read_text(encoding="utf-8")
        for needle in ('title="版面"', 'title="編輯版面"', "'預設'"):
            assert needle in layouts, f"LayoutsPanel missing {needle}"
        # PTZ preset recall: native pitch interpolates its own wrapped
        # delta (opposite sign to display pitch), tilt clamped, and the
        # recall logs saved/current/target for diagnosis.
        moves = (root / "Apps/Desktop/crates/pm-controller/src/moves.rs").read_text(encoding="utf-8")
        assert "wrap_angle(to.native_pitch - self.native_pitch)" in moves
        assert "self.native_pitch + pitch_delta" not in moves, \
            "lerp must not add display pitch delta to native pitch (tilt ceiling runaway)"
        assert "lerp_native_pitch_runs_opposite_display_pitch_and_wraps" in moves
        inp = (root / "Apps/Desktop/crates/pm-controller/src/input.rs").read_text(encoding="utf-8")
        for needle in ("recall saved pan=", "recall direct target sent",
                       "recall two halves: middle sent", "recall followup target sent",
                       "TILT_MIN, crate::moves::TILT_MAX"):
            assert needle in inp, f"input.rs missing {needle}"
        print("content checks: WB highlight+zh, multiview/general zh, PTZ tilt wrap fix+logs OK")
        # Power-cycle reconnect (log b47b5b58): stale has_picture must
        # not flip recovering->live, supervisor needs sustained live,
        # manual join stops the stale UDP retry loop, LAN probes
        # outlive BLE provisioning, silent Join retries fresh BLE.
        cam_pc = (root / "Apps/Desktop/crates/pm-desktop/src/camera.rs").read_text(encoding="utf-8")
        assert "has_picture = false;" in cam_pc.split("FromCamera::Recovering")[1].split("FromCamera::Lost")[0], \
            "Recovering must clear has_picture or phase flips back to live"
        con_pc = (root / "Apps/Desktop/crates/pm-desktop/src/connect.rs").read_text(encoding="utf-8")
        assert con_pc.count("sustained 1s") >= 2, "supervisor sustained-live check in both copies"
        assert '"live" | "live-start" | "datalink"' not in con_pc
        assert "manual station_join: stale link stopped" in con_pc
        assert "fast-connect manual: stale link stopped" in con_pc
        assert "Duration::from_secs(45)" not in con_pc, "LAN probe must outlive provisioning"
        assert con_pc.count("Duration::from_secs(300)") >= 10
        sta_pc = (root / "Apps/Desktop/crates/pm-desktop/src/station.rs").read_text(encoding="utf-8")
        for needle in ("silent_join", "fresh Bluetooth session retry",
                       "policy.attempts = 1", "reply_timeout.min(25.0)",
                       "timeout.min(Duration::from_secs(6))"):
            assert needle in sta_pc, f"station.rs missing {needle}"
        print("content checks: power-cycle reconnect stale-live/manual-stop/probe-life/fresh-BLE OK")
        # Album return + audio + power-cycle batch (logs 1989543a /
        # 2e16a800): bit-clear unacked exit must enable live view,
        # one resume loop only, shoot-mode switch on enable, 300 ms
        # audio lead with underrun log, Join resent while waiting,
        # supervisor takes over in 2.5 s and never dies silently.
        resume_rs = (root / "Apps/Desktop/crates/opc-media/src/resume.rs").read_text(encoding="utf-8")
        for needle in ("attempt < 2", "attempt < 8",
                       "ResumePolicy::action(2, false, false, false)"):
            assert needle in resume_rs, f"resume.rs missing {needle}"
        assert "if in_playback || !exit_acknowledged" not in resume_rs
        media_rs = (root / "Apps/Desktop/crates/pm-desktop/src/media.rs").read_text(encoding="utf-8")
        for needle in ("const RESUME_MOST: u32 = 14;",
                       "exit loop already running; not restarting it",
                       "commands.push(Command::SetShootingMode(mode));\n            commands.push(Command::LiveViewEnable);"):
            assert needle in media_rs, f"media.rs missing {needle}"
        playback_rs = (root / "Apps/Desktop/crates/pm-controller/src/playback.rs").read_text(encoding="utf-8")
        for needle in ("pub const AUDIO_LEAD_MS: i64 = 300;", "pts_remainder",
                       "clock_ms - AUDIO_LEAD_MS - self.pts", '"300 ms lead"'):
            assert needle in playback_rs, f"playback.rs missing {needle}"
        player_rs = (root / "Apps/Desktop/crates/pm-desktop/src/player.rs").read_text(encoding="utf-8")
        for needle in ("take_underruns", "audio underrun:", "samples.chunks(1024)",
                       "const MOST_QUEUED_SECONDS: f64 = 4.0;"):
            assert needle in player_rs, f"player.rs missing {needle}"
        sta2 = (root / "Apps/Desktop/crates/pm-desktop/src/station.rs").read_text(encoding="utf-8")
        assert "(0x07, 0x47) => Some(Duration::from_secs(8))" in sta2
        con2 = (root / "Apps/Desktop/crates/pm-desktop/src/connect.rs").read_text(encoding="utf-8")
        assert con2.count("supervisor started; giving same-address retries 2.5s") == 3
        assert "for _ in 0..60" not in con2
        print("content checks: album-return enable/audio lead+underrun/join-resend/supervisor OK")
        # Batch 2026-12-28: reconnect session-open candidates + 5
        # provision attempts, PC hotspot allowed (log e8715c78 ser8).
        # Audio-monitor speaker/probe and the 退出回放 button were
        # removed 2026-12-29 (user: both useless, delete); assert
        # they stay gone, automatic return-to-live stays.
        live_tsx = (root / "Apps/Mobile/src/features/live/LiveScreen.tsx").read_text(encoding="utf-8")
        for needle in ("monitor.audioMonitor", "monitor.exitPlayback",
                       "退出回放", "force: true", "監聽聲音"):
            assert needle not in live_tsx, f"LiveScreen still has {needle}"
        assert "force_exit_playback" not in media_rs
        assert "return-to-live: sent exit-playback" in media_rs
        lan_rs = (root / "Apps/Desktop/crates/opc-camera/src/lan.rs").read_text(encoding="utf-8")
        assert "read_identity_or_open" in lan_rs
        assert "pc_hotspot_allows" in sta2 and "192, 168, 137, 1" in sta2
        assert con2.count("pc_hotspot_allows") >= 3
        sess_rs = (root / "Apps/Desktop/crates/opc-camera/src/session.rs").read_text(encoding="utf-8")
        assert "unknown_packets" not in sess_rs
        link_rs = (root / "Apps/Desktop/crates/pm-controller/src/link.rs").read_text(encoding="utf-8")
        assert "audio-monitor probe" not in link_rs
        print("content checks: removed audio-monitor/exit-playback, reconnect/hotspot kept OK")
        # Batch 2026-12-28b: Windows-profile/hotspot password recovery
        # so auto-reconnect BLE wake is not skipped (log f9f4d866).
        assert "pub fn windows_wifi_password" in sta2
        assert "Key Content" in sta2 and "hostednetwork" in sta2
        assert con2.count("windows_wifi_password") >= 4
        assert con2.count("hotspot_saved") >= 4
        print("content checks: windows password recovery OK")
    print("SIMULATION OK")


if __name__ == "__main__":
    main()
