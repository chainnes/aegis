from pathlib import Path
import importlib.util


ROOT = Path(__file__).resolve().parent.parent


def test_firmware_docs_are_labeled_reference_starter():
    readme = (ROOT / "firmware" / "README.md").read_text(encoding="utf-8")
    architecture = (ROOT / "firmware" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    main = (ROOT / "firmware" / "esp32_micropython" / "main.py").read_text(encoding="utf-8")
    assert "reference starter" in readme.lower()
    assert "not flight-certified" in readme.lower()
    assert "MAVLink" in architecture
    assert "REFERENCE STARTER CODE" in main


def test_mavlink_heartbeat_packer_length_and_stx():
    path = ROOT / "firmware" / "esp32_micropython" / "mavlink_lite.py"
    spec = importlib.util.spec_from_file_location("mavlink_lite", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    frame = module.pack_heartbeat(seq=1)
    assert frame[0] == 0xFE
    # STX + 5 header bytes + 9 payload + 2 checksum
    assert len(frame) == 17
    assert frame[5] == 0  # HEARTBEAT msgid


def test_dashboard_files_exist_and_are_english():
    html = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
    assert 'lang="en"' in html
    assert "Waypoint mission planner" in html
    assert "Failsafe status" in html
    assert (ROOT / "dashboard" / "js" / "app.js").exists()
    assert (ROOT / "dashboard" / "_headers").exists()
