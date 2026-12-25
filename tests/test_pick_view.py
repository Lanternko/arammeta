import json

from aram_nn.desktop import webview_host


def test_page_ships_with_the_render_hook():
    page = (webview_host.PAGE_DIR / "index.html").read_text(encoding="utf-8")
    assert "window.aramPick" in page
    assert "chrome.webview.postMessage" in page


def test_payload_script_embeds_json_and_waits_for_hook():
    script = webview_host.payload_script({"title": "安妮", "bench": []})
    assert "window.aramPick.render(" in script
    assert json.dumps({"title": "安妮", "bench": []}, ensure_ascii=False) in script


def test_asset_url_only_serves_files_under_the_asset_dir(tmp_path):
    icon = tmp_path / "icons" / "1.png"
    icon.parent.mkdir()
    icon.write_bytes(b"")
    assert webview_host.asset_url(tmp_path, icon) == "https://assets.aram/icons/1.png"
    assert webview_host.asset_url(tmp_path / "icons", tmp_path / "other.png") == ""
    assert webview_host.asset_url(tmp_path, None) == ""


def test_html_pick_render_requests_quick_picks_for_current_champion():
    import importlib.util
    from pathlib import Path
    from types import SimpleNamespace

    spec = importlib.util.spec_from_file_location(
        "recommend_gui_under_test",
        Path(__file__).resolve().parents[1] / "scripts" / "recommend_gui.py",
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    requested: list[int] = []
    pushed: list[bool] = []
    app = mod.RecommenderApp.__new__(mod.RecommenderApp)
    app.id_to_name = {103: "阿璃"}
    app.quick_source = object()
    app.header = SimpleNamespace(config=lambda **_kw: None)
    app.subheader = SimpleNamespace(config=lambda **_kw: None)
    app._html_pick_ready = lambda: True
    app._request_quick_picks = lambda cid: requested.append(cid)
    app._clear_body = lambda: None
    app._show_matchup = lambda _html: None
    app._push_web_pick = lambda: pushed.append(True)

    parsed = SimpleNamespace(my_current_id=103, my_cell_id=2, my_team_ids=[103, 1, 2, 3, 4])
    app._render(parsed, [], [], None)

    assert requested == [103]
    assert pushed == [True]


def _load_gui_module():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "recommend_gui_ux_test",
        Path(__file__).resolve().parents[1] / "scripts" / "recommend_gui.py",
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_lcu_event_wake_filter_and_wait_or_wake():
    import threading
    import time
    from aram_nn.lcu.events import LCUApiEvent

    mod = _load_gui_module()
    assert mod._should_wake_on_lcu_event(LCUApiEvent("/lol-champ-select/v1/session", "Update", {}, {}))
    assert mod._should_wake_on_lcu_event(LCUApiEvent("/lol-gameflow/v1/gameflow-phase", "Update", "ChampSelect", {}))
    assert not mod._should_wake_on_lcu_event(LCUApiEvent("/lol-chat/v1/friends", "Update", [], {}))

    stop = threading.Event()
    wake = threading.Event()
    threading.Timer(0.05, wake.set).start()
    t0 = time.monotonic()
    stopped = mod._wait_or_wake(stop, wake, 2.0)
    elapsed = time.monotonic() - t0
    assert stopped is False
    assert elapsed < 0.5
    assert not wake.is_set()

    stop.set()
    assert mod._wait_or_wake(stop, wake, 2.0) is True


def test_format_phase_label_translates_known_phases_and_suffixes():
    mod = _load_gui_module()
    assert mod._format_phase_label("Lobby") == "房間大廳"
    assert mod._format_phase_label("Matchmaking") == "配對列隊中"
    assert mod._format_phase_label("InProgress (live data unavailable)") == "遊戲中（遊戲資料載入中）"
    assert mod._format_phase_label("ChampSelect (session incomplete)") == "選角中（選角資料載入中）"
    assert mod._format_phase_label("CustomPhase") == "CustomPhase"
