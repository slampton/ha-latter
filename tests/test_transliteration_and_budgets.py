"""Unit tests for pure-stdlib non-Latin transliteration, host-adaptive MediaBudgetManager, and CallHub N>2 jitter queueing."""

from __future__ import annotations

import array
import asyncio
from pathlib import Path
import struct
from types import SimpleNamespace
from typing import Any, cast

from homeassistant.core import HomeAssistant
import pytest

from custom_components.latter import media_cache
from custom_components.latter.intercom.call_hub import CallHub
from custom_components.latter.intercom.session import (
    INTERCOM_FLAG_TALKING,
    INTERCOM_FRAME_SAMPLES,
    INTERCOM_MIX_JITTER_MAX_FRAMES,
    CallParticipant,
    CallSession,
    pack_audio_frame,
    unpack_audio_frame,
)
from custom_components.latter.media_cache import (
    CONSTRAINED_HOST_MAX_RAM_BYTES,
    MID_TIER_HOST_MAX_RAM_BYTES,
    MediaBudgetManager,
    classify_media_host_tier,
    detect_host_total_ram_bytes,
    recommended_media_pool_limits,
)
from custom_components.latter.protocol_codec import (
    FIRMWARE_BAKED_GLYPHS,
    clean_proto_text,
)
from custom_components.latter.site_runtime import SiteRuntime, build_site_media_budget

GIB: int = 1024**3


def _make_const_pcm16(sample_val: int) -> bytes:
    """Build a 20 ms (320-sample, 640-byte) little-endian PCM16 frame with constant `sample_val`."""
    return struct.pack(f"<{INTERCOM_FRAME_SAMPLES}h", *([sample_val] * INTERCOM_FRAME_SAMPLES))


def _decode_first_sample(frame: bytes) -> int:
    """Unpack a binary intercom WebSocket frame and return its first PCM16 sample."""
    unpacked = unpack_audio_frame(frame)
    assert unpacked is not None
    _flags, _seq, _ts, pcm = unpacked
    samples = array.array("h")
    samples.frombytes(pcm)
    return int(samples[0])


# ---------------------------------------------------------------------------
# Challenge 7 — Pure-stdlib Non-Latin -> Firmware-Baked Latin Transliteration
# ---------------------------------------------------------------------------


def test_firmware_baked_glyphs_match_gui_yaml_and_dag_leaf_contract() -> None:
    """Verify `FIRMWARE_BAKED_GLYPHS` matches `modules/gui.yaml` 1:1 and `mdi_pack.py` is a DAG stdlib leaf."""
    repo_root = Path(__file__).resolve().parents[1]
    dag_checks_path = repo_root / "tools" / "verify_ha" / "dag_checks.py"
    dag_src = dag_checks_path.read_text(encoding="utf-8")
    assert '"mdi_pack.py"' in dag_src
    assert '"protocol_codec.py"' in dag_src

    gui_yaml = repo_root.parent / "esphome-latter-core" / "modules" / "gui.yaml"
    if gui_yaml.is_file():
        lines = [
            line.strip()
            for line in gui_yaml.read_text(encoding="utf-8").splitlines()
            if "ABCDEFGHIJKLMNOPQRSTUVWXYZ" in line and "\u00a1\u00a2\u00a3" in line
        ]
        assert lines
        glyph_str = lines[0][2:-1].replace("''", "'")
        assert set(glyph_str) == set(FIRMWARE_BAKED_GLYPHS)


def test_clean_proto_text_preserves_ascii_fast_path_and_baked_latin_accents() -> None:
    """ASCII fast path, Latin-1 + baked Extended-A preservation, NFC composition, and Extended-B folding."""
    assert clean_proto_text("  Studio   Kitchen | Area 1  ") == "Studio Kitchen | Area 1"
    assert clean_proto_text("Caf\u00e9 \u00fcber ni\u00f1o \u0141\u00f3d\u017a \u010cesk\u00fd") == (
        "Caf\u00e9 \u00fcber ni\u00f1o \u0141\u00f3d\u017a \u010cesk\u00fd"
    )
    assert clean_proto_text("\u0130stanbul Dvo\u0159\u00e1k \u014csaka Bj\u00f6rk") == (
        "\u0130stanbul Dvo\u0159\u00e1k \u014csaka Bj\u00f6rk"
    )
    # Typographic symbols baked into firmware Roboto fonts are preserved natively
    typographic = "\u2022 \u2014 \u2013 \u2026 \u2018Hi\u2019 \u201cOK\u201d 22\u00b0 \u20ac9 \u2122"
    assert clean_proto_text(typographic) == typographic

    # macOS NFD decomposed accents compose via NFC into firmware-supported glyphs
    assert clean_proto_text("Cafe\u0301 Mu\u0308nchen") == "Caf\u00e9 M\u00fcnchen"

    # Unbaked Latin Extended-A/B/Additional & compatibility characters fold cleanly via NFKD
    assert clean_proto_text("Nguy\u1ec5n Ph\u1edf \u021aar\u0103 \u0108e\u0125io") == (
        "Nguyen Pho Tar\u0103 Cehio"
    )
    assert clean_proto_text("\u0126al S\u00e1pmi \u014a \u1e9e \ufb01\ufb02 21\u2103 \u21165") == (
        "Hal S\u00e1pmi Ng SS fifl 21\u00b0C No5"
    )
    # Soft hyphen & zero-width joiners strip without inserting unwanted spaces
    assert clean_proto_text("Wi\u00adFi\u200bSetup\ufeff") == "WiFiSetup"


def test_clean_proto_text_cyrillic_transliteration_and_casing() -> None:
    """Russian, Ukrainian, Belarusian, and Serbian Cyrillic transliterate with proper digraph casing."""
    # Russian: "Привет, Мир!" & "Чайковский — Щелкунчик" & "Ольга Соловьёва"
    ru_hello = "\u041f\u0440\u0438\u0432\u0435\u0442, \u041c\u0438\u0440!"
    assert clean_proto_text(ru_hello) == "Privet, Mir!"

    tchaikovsky = (
        "\u0427\u0430\u0439\u043a\u043e\u0432\u0441\u043a\u0438\u0439 \u2014 "
        "\u0429\u0435\u043b\u043a\u0443\u043d\u0447\u0438\u043a"
    )
    assert clean_proto_text(tchaikovsky) == "Chaykovskiy \u2014 Shchelkunchik"

    olga = "\u041e\u043b\u044c\u0433\u0430 \u0421\u043e\u043b\u043e\u0432\u044c\u0451\u0432\u0430"
    assert clean_proto_text(olga) == "Olga Solovyova"

    # ALL-CAPS digraphs ("БОРЩ ЯЛТА ЖУК") stay uppercase instead of "Borshch"
    all_caps = "\u0411\u041e\u0420\u0429 \u042f\u041b\u0422\u0410 \u0416\u0423\u041a"
    assert clean_proto_text(all_caps) == "BORSHCH YALTA ZHUK"

    # Ukrainian ("Київ Львів Євген Їжак Ґанок"), Belarusian ("Ўладзімір"), Serbian ("Ђорђе Љубљана Његош Џез")
    ukr = "\u041b\u044c\u0432\u0456\u0432 \u0404\u0432\u0433\u0435\u043d \u0407\u0436\u0430\u043a \u0490\u0430\u043d\u043e\u043a"
    assert clean_proto_text(ukr) == "Lviv Yevgen Yizhak Ganok"
    bel = "\u040e\u043b\u0430\u0434\u0437\u0456\u043c\u0456\u0440"
    assert clean_proto_text(bel) == "Uladzimir"
    srb = "\u0402\u043e\u0440\u0452\u0435 \u0409\u0443\u0431\u0459\u0430\u043d\u0430 \u040a\u0435\u0433\u043e\u0448 \u040f\u0435\u0437"
    assert clean_proto_text(srb) == "Djordje Ljubljana Njegosh Dzhez"

    # Combining stress accent on Cyrillic vowel ("Москва́")
    assert clean_proto_text("\u041c\u043e\u0441\u043a\u0432\u0430\u0301") == "Moskva"


def test_clean_proto_text_greek_monotonic_and_polytonic() -> None:
    """Monotonic and polytonic Greek transliterate deterministically via NFKD + ISO 843/ELOT 743."""
    # "Αθήνα & Θεσσαλονίκη"
    cities = "\u0391\u03b8\u03ae\u03bd\u03b1 & \u0398\u03b5\u03c3\u03c3\u03b1\u03bb\u03bf\u03bd\u03af\u03ba\u03b7"
    assert clean_proto_text(cities) == "Athina & Thessaloniki"

    # "Μίκης Θεοδωράκης — Ωμέγα Ψυχή"
    artist = (
        "\u039c\u03af\u03ba\u03b7\u03c2 \u0398\u03b5\u03bf\u03b4\u03c9\u03c1\u03ac\u03ba\u03b7\u03c2 "
        "\u2014 \u03a9\u03bc\u03ad\u03b3\u03b1 \u03a8\u03c5\u03c7\u03ae"
    )
    assert clean_proto_text(artist) == "Mikis Theodorakis \u2014 Omega Psychi"

    # ALL-CAPS digraphs ("ΘΕΣΣΑΛΟΝΙΚΗ ΨΥΧΗ")
    assert clean_proto_text("\u0398\u0395\u03a3\u03a3\u0391\u039b\u039f\u039d\u0399\u039a\u0397 \u03a8\u03a5\u03a7\u0397") == (
        "THESSALONIKI PSYCHI"
    )

    # Polytonic Greek Extended (`U+1F00..U+1FFF`): "Ἀθῆναι Ἑλλάς"
    assert clean_proto_text("\u1f08\u03b8\u1fc6\u03bd\u03b1\u03b9 \u1f19\u03bb\u03bb\u03ac\u03c2") == (
        "Athinai Ellas"
    )


def test_clean_proto_text_japanese_hiragana_and_katakana_hepburn() -> None:
    """Hiragana & Katakana (incl. choonpu, sokuon, yoon, loanword digraphs, and halfwidth) -> Hepburn."""
    # Hiragana: "とうきょう しんぶん がっこう にっぽん まっちゃ りょこう いすゞ"
    hiragana = (
        "\u3068\u3046\u304d\u3087\u3046 \u3057\u3093\u3076\u3093 "
        "\u304c\u3063\u3053\u3046 \u306b\u3063\u307d\u3093 "
        "\u307e\u3063\u3061\u3083 \u308a\u3087\u3053\u3046 \u3044\u3059\u309e"
    )
    assert clean_proto_text(hiragana) == "toukyou shinbun gakkou nippon matcha ryokou isuzu"

    # Katakana: "コーヒー コンピューター ベッド パーティー ファントム ジョン・レノン"
    katakana = (
        "\u30b3\u30fc\u30d2\u30fc \u30b3\u30f3\u30d4\u30e5\u30fc\u30bf\u30fc "
        "\u30d9\u30c3\u30c9 \u30d1\u30fc\u30c6\u30a3\u30fc "
        "\u30d5\u30a1\u30f3\u30c8\u30e0 \u30b8\u30e7\u30f3\u30fb\u30ec\u30ce\u30f3"
    )
    assert clean_proto_text(katakana) == "koohii konpyuutaa beddo paatii fantomu jon renon"

    # NFD decomposed dakuten ("か\u3099") + halfwidth Katakana ("ｺﾝﾋﾟｭｰﾀｰ") + CJK punctuation
    assert clean_proto_text("\u304b\u3099\u3001\uff7a\uff9d\uff8b\uff9f\uff6d\uff70\uff80\uff70\u3002") == (
        "ga, konpyuutaa."
    )


def test_clean_proto_text_korean_hangul_and_fullwidth_ascii() -> None:
    """Hangul syllables (precomposed & NFD Jamo), compatibility Jamo, and fullwidth ASCII."""
    # "서울 부산 안녕하세요 방탄소년단 강남 ㅋㅋ"
    hangul = (
        "\uc11c\uc6b8 \ubd80\uc0b0 \uc548\ub155\ud558\uc138\uc694 "
        "\ubc29\ud0c4\uc18c\ub144\ub2e8 \uac15\ub0a8 \u314b\u314b"
    )
    assert clean_proto_text(hangul) == "seoul busan annyeonghaseyo bangtansonyeondan gangnam kk"

    # macOS NFD Conjoining Jamo for "서울" (`\u1109\u1165\u110b\u116e\u11af`)
    assert clean_proto_text("\u1109\u1165\u110b\u116e\u11af") == "seoul"

    # Fullwidth ASCII + Ideographic space (`U+3000`)
    fullwidth = "\uff28\uff45\uff4c\uff4c\uff4f\uff0c\u3000\uff37\uff4f\uff52\uff4c\uff44\uff01\u3000\uff11\uff12\uff13"
    assert clean_proto_text(fullwidth) == "Hello, World! 123"


def test_clean_proto_text_utf8_byte_budget_after_transliteration_expansion() -> None:
    """Multi-character transliteration expansion (e.g. 'Щ' -> 'SHCH') still obeys `max_bytes` strictly."""
    # Each 'Щ' (2 UTF-8 bytes) expands to 4 ASCII bytes ("SHCH" in all-caps); 8 chars -> 32 bytes before cap.
    expanding = "\u0429" * 8
    assert clean_proto_text(expanding) == "SHCH" * 8
    for budget in range(1, 25):
        capped = clean_proto_text(expanding, max_bytes=budget)
        assert len(capped.encode("utf-8")) <= budget

    # Mixed 2-byte preserved Latin-1 ('é') + expanding Cyrillic/Kana never splits UTF-8 codepoints
    mixed = "Caf\u00e9 \u0429\u0435\u043b\u043a\u0443\u043d\u0447\u0438\u043a \u30b3\u30f3\u30d4\u30e5\u30fc\u30bf\u30fc"
    for budget in range(1, 40):
        out = clean_proto_text(mixed, max_bytes=budget)
        raw = out.encode("utf-8")
        assert len(raw) <= budget
        assert "\ufffd" not in out
        assert all(ch in FIRMWARE_BAKED_GLYPHS for ch in out)


# ---------------------------------------------------------------------------
# Challenge 5a — CallHub N>2 4-Frame (80 ms) Per-Sender Jitter Deque
# ---------------------------------------------------------------------------


def _make_call_hub_hass() -> HomeAssistant:
    """Create a minimal `HomeAssistant`-typed loop host for unit-testing `CallHub` audio routing."""
    stub = SimpleNamespace(
        async_create_background_task=lambda coro, name="": asyncio.create_task(coro, name=name)
    )
    return cast("HomeAssistant", stub)


async def test_call_hub_multiparty_jitter_deque_preserves_2frame_burst_and_caps_at_4() -> None:
    """Verify N=3 multi-party mixer pops 1 frame/tick per sender so 2-frame Wi-Fi/GC bursts lose zero frames."""
    hub = CallHub(_make_call_hub_hass())
    part_a = CallParticipant(
        subentry_id="sub_a",
        device_slug="desk_a",
        device_name="Desk A",
        duplex="full",
        muted=False,
        talking=True,
        connected=True,
    )
    part_b = CallParticipant(
        subentry_id="sub_b",
        device_slug="desk_b",
        device_name="Desk B",
        duplex="full",
        muted=False,
        talking=True,
        connected=True,
    )
    part_c = CallParticipant(
        subentry_id="sub_c",
        device_slug="desk_c",
        device_name="Desk C",
        duplex="full",
        muted=False,
        talking=True,
        connected=True,
    )
    sess = CallSession(
        call_id="c_mp3",
        kind="area",
        state="active",
        caller_subentry_id="sub_a",
        target_id="office",
        target_name="Office",
        participants={"sub_a": part_a, "sub_b": part_b, "sub_c": part_c},
    )
    hub._sessions["c_mp3"] = sess

    try:
        # Deliver a 2-frame burst from A (samples 1000, then 2000) + 1 simultaneous frame from B (sample 500)
        # synchronously before the first 20 ms mixer tick executes.
        frame_a1 = pack_audio_frame(_make_const_pcm16(1000), seq=1, ts_ms=20, flags=INTERCOM_FLAG_TALKING)
        frame_a2 = pack_audio_frame(_make_const_pcm16(2000), seq=2, ts_ms=40, flags=INTERCOM_FLAG_TALKING)
        frame_b1 = pack_audio_frame(_make_const_pcm16(500), seq=1, ts_ms=20, flags=INTERCOM_FLAG_TALKING)

        hub.route_uplink_frame("c_mp3", "sub_a", frame_a1)
        hub.route_uplink_frame("c_mp3", "sub_a", frame_a2)
        hub.route_uplink_frame("c_mp3", "sub_b", frame_b1)

        assert len(sess.mix_buffers["sub_a"]) == 2
        assert len(sess.mix_buffers["sub_b"]) == 1
        assert sess.mixer_task is not None

        # Wait for both 20 ms burst ticks AND the 5-tick (100 ms) idle auto-stop
        await asyncio.wait_for(sess.mixer_task, timeout=1.0)
        assert sess.mix_buffers == {}

        # Listener C receives BOTH ticks: Tick 1 = A1 + B1 (1500), Tick 2 = A2 (2000)
        assert part_c.rx_queue.qsize() == 2
        c_tick1 = _decode_first_sample(part_c.rx_queue.get_nowait())
        c_tick2 = _decode_first_sample(part_c.rx_queue.get_nowait())
        assert (c_tick1, c_tick2) == (1500, 2000)

        # Participant B hears A1 (1000) on Tick 1 and A2 (2000) on Tick 2 (zero self-echo)
        assert part_b.rx_queue.qsize() == 2
        assert _decode_first_sample(part_b.rx_queue.get_nowait()) == 1000
        assert _decode_first_sample(part_b.rx_queue.get_nowait()) == 2000

        # Participant A hears B1 (500) on Tick 1 only
        assert part_a.rx_queue.qsize() == 1
        assert _decode_first_sample(part_a.rx_queue.get_nowait()) == 500

        # Verify 5-frame burst caps per-sender deque at `INTERCOM_MIX_JITTER_MAX_FRAMES == 4` (oldest dropped)
        assert INTERCOM_MIX_JITTER_MAX_FRAMES == 4
        for idx, sample in enumerate((10, 20, 30, 40, 50), start=10):
            hub.route_uplink_frame(
                "c_mp3",
                "sub_a",
                pack_audio_frame(_make_const_pcm16(sample), seq=idx, ts_ms=idx * 20, flags=INTERCOM_FLAG_TALKING),
            )
        assert len(sess.mix_buffers["sub_a"]) == 4
        assert sess.mixer_task is not None
        await asyncio.wait_for(sess.mixer_task, timeout=1.0)
        c_samples = [
            _decode_first_sample(part_c.rx_queue.get_nowait())
            for _ in range(part_c.rx_queue.qsize())
        ]
        assert c_samples == [20, 30, 40, 50]
    finally:
        sess.cancel_timers()


def test_call_hub_2party_fast_path_bypasses_mixer() -> None:
    """Verify <=2 participant calls remain on the zero-DSP O(1) raw-bytes forward path."""
    hub = CallHub(_make_call_hub_hass())
    part_a = CallParticipant(
        subentry_id="sub_a",
        device_slug="desk_a",
        device_name="Desk A",
        duplex="full",
        talking=True,
        connected=True,
    )
    part_b = CallParticipant(
        subentry_id="sub_b",
        device_slug="desk_b",
        device_name="Desk B",
        duplex="full",
        talking=True,
        connected=True,
    )
    sess = CallSession(
        call_id="c_2p",
        kind="device",
        state="active",
        caller_subentry_id="sub_a",
        target_id="desk_b",
        target_name="Desk B",
        participants={"sub_a": part_a, "sub_b": part_b},
    )
    hub._sessions["c_2p"] = sess

    raw_frame = pack_audio_frame(_make_const_pcm16(777), seq=3, ts_ms=60, flags=INTERCOM_FLAG_TALKING)
    hub.route_uplink_frame("c_2p", "sub_a", raw_frame)
    assert sess.mix_buffers == {}
    assert sess.mixer_task is None
    assert part_b.rx_queue.get_nowait() is raw_frame


# ---------------------------------------------------------------------------
# Challenge 5b — Host-Adaptive MediaBudgetManager RAM Tiers & Detection
# ---------------------------------------------------------------------------


def test_recommended_media_pool_limits_and_budget_ram_scaling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify 2 GiB (constrained), 6 GiB (mid), 16 GiB (full), None fallback, and explicit kwarg overrides."""
    assert int(4.5 * GIB) == CONSTRAINED_HOST_MAX_RAM_BYTES
    assert int(7.5 * GIB) == MID_TIER_HOST_MAX_RAM_BYTES

    # 1) Constrained SBCs (<= 4.5 GiB: 2 GiB Pi 4 / 4 GiB HA Green)
    for ram in (2 * GIB, 4 * GIB, CONSTRAINED_HOST_MAX_RAM_BYTES):
        assert classify_media_host_tier(ram) == "constrained"
        assert recommended_media_pool_limits(ram) == {
            "video": 2,
            "audio": 2,
            "grid": 1,
            "image": 2,
        }
    b_2gb = MediaBudgetManager(total_ram_bytes=2 * GIB)
    assert b_2gb.host_tier == "constrained"
    assert b_2gb.host_total_ram_bytes == 2 * GIB
    assert b_2gb.pool_limits == {"video": 2, "audio": 2, "grid": 1, "image": 2}
    assert b_2gb.max_total_async == 7
    snap_2gb = b_2gb.snapshot()
    assert snap_2gb["caps"] == {"video": 2, "audio": 2, "grid": 1, "image": 2}
    assert snap_2gb["host_tier"] == "constrained"
    assert snap_2gb["host_ram_bytes"] == 2 * GIB

    # 2) Mid-tier hosts (4.5 GiB < RAM <= 7.5 GiB: e.g. 6 GiB VM / 7 GiB runner)
    for ram in (CONSTRAINED_HOST_MAX_RAM_BYTES + 1, 6 * GIB, MID_TIER_HOST_MAX_RAM_BYTES):
        assert classify_media_host_tier(ram) == "mid"
        assert recommended_media_pool_limits(ram) == {
            "video": 4,
            "audio": 3,
            "grid": 1,
            "image": 2,
        }
    b_6gb = MediaBudgetManager(total_ram_bytes=6 * GIB)
    assert b_6gb.host_tier == "mid"
    assert b_6gb.pool_limits == {"video": 4, "audio": 3, "grid": 1, "image": 2}
    assert b_6gb.max_total_async == 10

    # 3) Full hosts (> 7.5 GiB or None fallback)
    for ram in (MID_TIER_HOST_MAX_RAM_BYTES + 1, 16 * GIB, None):
        assert classify_media_host_tier(ram) == "full"
        assert recommended_media_pool_limits(ram) == {
            "video": 6,
            "audio": 4,
            "grid": 2,
            "image": 2,
        }
    b_16gb = MediaBudgetManager(total_ram_bytes=16 * GIB)
    assert b_16gb.host_tier == "full"
    assert b_16gb.pool_limits == {"video": 6, "audio": 4, "grid": 2, "image": 2}
    assert b_16gb.max_total_async == 14

    # 4) Explicit integer kwargs override individual pools deterministically
    b_override = MediaBudgetManager(total_ram_bytes=2 * GIB, max_video=5, max_grid=3)
    assert b_override.pool_limits == {"video": 5, "audio": 2, "grid": 3, "image": 2}
    assert b_override.capacity_for("video") == 5
    assert b_override.capacity_for("audio") == 2

    # 5) SiteRuntime & default MediaBudgetManager() consult detect_host_total_ram_bytes() dynamically
    monkeypatch.setattr(media_cache, "detect_host_total_ram_bytes", lambda: 2 * GIB)
    site_constrained = SiteRuntime(site_id="sbc_site")
    assert site_constrained.media_budget.host_tier == "constrained"
    assert site_constrained.media_budget.pool_limits == {
        "video": 2,
        "audio": 2,
        "grid": 1,
        "image": 2,
    }
    assert build_site_media_budget(total_ram_bytes=6 * GIB).pool_limits == {
        "video": 4,
        "audio": 3,
        "grid": 1,
        "image": 2,
    }


def test_detect_host_total_ram_bytes_cross_platform_readers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify `/proc/meminfo`, POSIX `sysconf`, Windows `GlobalMemoryStatusEx`, and safe `None` fallback."""
    # Real current host detection returns a positive integer
    real_ram = detect_host_total_ram_bytes()
    assert real_ram is not None and real_ram > 0

    # Linux /proc/meminfo reader
    meminfo_ok = tmp_path / "meminfo_ok"
    meminfo_ok.write_text("MemTotal:        3981312 kB\nMemFree:          512000 kB\n", encoding="utf-8")
    assert media_cache._read_linux_meminfo_bytes(meminfo_ok) == 3981312 * 1024

    meminfo_bad = tmp_path / "meminfo_bad"
    meminfo_bad.write_text("MemTotal:   not_an_int kB\n", encoding="utf-8")
    assert media_cache._read_linux_meminfo_bytes(meminfo_bad) is None
    assert media_cache._read_linux_meminfo_bytes(tmp_path / "missing_meminfo") is None

    # POSIX sysconf fallback when /proc/meminfo is absent
    def _fake_sysconf(name: str) -> int:
        return 4096 if name == "SC_PAGE_SIZE" else 1_048_576  # 4 GiB

    monkeypatch.setattr(media_cache, "_read_linux_meminfo_bytes", lambda: None)
    monkeypatch.setattr(media_cache.os, "sysconf", _fake_sysconf, raising=False)
    assert media_cache._read_posix_sysconf_ram_bytes() == 4 * GIB
    assert detect_host_total_ram_bytes() == 4 * GIB

    # Safe `None` fallback when all platform probes fail -> `recommended_media_pool_limits()` falls back to Full
    def _broken_sysconf(_name: str) -> Any:
        raise OSError("unsupported")

    monkeypatch.setattr(media_cache.os, "sysconf", _broken_sysconf, raising=False)
    monkeypatch.setattr(media_cache, "_read_windows_ram_bytes", lambda: None)
    assert detect_host_total_ram_bytes() is None
    assert recommended_media_pool_limits() == {"video": 6, "audio": 4, "grid": 2, "image": 2}
