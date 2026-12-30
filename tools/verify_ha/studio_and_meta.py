"""Repository metadata, full version lockstep, Studio XHR/CSS, and clock checks."""

from __future__ import annotations

import ast
import gzip
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tomllib
from typing import Final

SKIP_DIRS: Final[frozenset[str]] = frozenset(
    {
        ".git",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".hypothesis",
        ".esphome",
        "node_modules",
        ".coverage",
        "htmlcov",
        ".venv",
        "venv",
    }
)

TEXT_EXTS: Final[frozenset[str]] = frozenset(
    {".py", ".json", ".yaml", ".yml", ".js", ".ts", ".mjs", ".md", ".toml"}
)

MIN_STUDIO_REV_FLOOR: Final = 1
MIN_OPEN_ARGS: Final = 2

BANNED_MOCK_SHIMS: Final[tuple[str, ...]] = (
    "tests/harness",
    "tests/harness/fake_ha_core.py",
    "frontend_src/test/dom-shim.ts",
    "frontend_src/test/fake-store.ts",
)

XHR_ALLOWED_TS_REL_PATH: Final = "frontend_src/src/api/ws-client.ts"
STUDIO_MAIN_BUNDLE_REL_PATH: Final = "custom_components/latter/frontend/latter-studio.js"
STUDIO_UPLOAD_PATH: Final = "/api/latter/wallpaper/upload"

BANNED_TERMS_RE: Final = re.compile(r"\b(household|households|fleet|fleets)\b", re.IGNORECASE)
SINGLE_QUOTED_PLACEHOLDER_RE: Final = re.compile(r"'\{[a-zA-Z0-9_]+\}'")
HASSFEST_TRANSLATION_KEY_RE: Final = re.compile(r"^(?!-|_)[a-z0-9-_]+(?<!-|_)$")


def iter_repo_files(base: Path) -> list[Path]:
    files: list[Path] = []
    if not base.is_dir():
        return files
    for cur_root, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        root_path = Path(cur_root)
        files.extend(root_path / fname for fname in sorted(filenames))
    return files


DEFAULT_CMD_TIMEOUT_S: Final[float] = 180.0
WORKFLOW_JOB_TIMEOUT_MAX_MIN: Final[int] = 60


def _run_trusted_cmd(
    cmd: list[str],
    cwd: Path,
    *,
    timeout: float | None = DEFAULT_CMD_TIMEOUT_S,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(  # noqa: S603, RUF100
            cmd,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        out = (
            exc.stdout.decode("utf-8", errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        err = (
            exc.stderr.decode("utf-8", errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
        msg = f"Command timed out after {timeout}s: {' '.join(cmd)}"
        err = f"{err}\n{msg}".strip() if err else msg
        return subprocess.CompletedProcess(args=cmd, returncode=124, stdout=out, stderr=err)


def _check_hassfest_keys(
    obj: object,
    rel: str,
    path_prefix: str,
    failures: list[str],
) -> None:
    if isinstance(obj, dict):
        for key, val in obj.items():
            dotted = f"{path_prefix}.{key}" if path_prefix else str(key)
            if not isinstance(key, str) or not HASSFEST_TRANSLATION_KEY_RE.match(key):
                failures.append(
                    f"[HASSFEST ICONS] {rel} has invalid translation key {key!r} at "
                    f"{dotted!r} (must match ^(?!-|_)[a-z0-9-_]+(?<!-|_)$)"
                )
            _check_hassfest_keys(val, rel, dotted, failures)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_hassfest_keys(item, rel, f"{path_prefix}[{idx}]", failures)


def _parse_structured_file(
    rel: str,
    suffix: str,
    txt: str,
    parsed_latter_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    if suffix == ".py":
        try:
            tree = ast.parse(txt, filename=rel)
            if rel.startswith("custom_components/latter/"):
                parsed_latter_trees[rel] = tree
        except SyntaxError as exc:
            failures.append(f"[PYTHON AST] {rel}:{exc.lineno}: {exc.msg}")
    elif suffix == ".json":
        try:
            json.loads(txt)
        except ValueError as exc:
            failures.append(f"[JSON] {rel} failed JSON parse: {exc}")
    elif suffix == ".toml":
        try:
            tomllib.loads(txt)
        except tomllib.TOMLDecodeError as exc:
            failures.append(f"[TOML] {rel} failed TOML parse: {exc}")


def scan_repo_files(
    root: Path,
    failures: list[str],
) -> dict[str, ast.Module]:
    """Validate UTF-8 no-BOM, Python/JSON/TOML syntax, and terminology."""
    parsed_latter_trees: dict[str, ast.Module] = {}
    for path in iter_repo_files(root):
        suffix = path.suffix.lower()
        if suffix not in TEXT_EXTS:
            continue
        raw = path.read_bytes()
        rel = path.relative_to(root).as_posix()
        if raw.startswith(b"\xef\xbb\xbf"):
            failures.append(f"[UTF8 NO-BOM] {rel} starts with a UTF-8 BOM")
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            failures.append(f"[UTF8] {rel} is not valid UTF-8: {exc}")
            continue

        _parse_structured_file(rel, suffix, txt, parsed_latter_trees, failures)
        if rel.startswith(("custom_components/", "frontend_src/src/")):
            low = txt.lower()
            if "household" in low or "fleet" in low:
                m_term = BANNED_TERMS_RE.search(txt)
                if m_term:
                    failures.append(
                        f"[TERMINOLOGY] {rel} contains banned term {m_term.group(0)!r}"
                    )
    return parsed_latter_trees


def _check_entity_icons_parity(
    icons_data: dict[str, object],
    strings_entity: object,
    failures: list[str],
) -> None:
    icons_entity = icons_data.get("entity")
    if not isinstance(icons_entity, dict) or not isinstance(strings_entity, dict):
        failures.append(
            "[HASSFEST ICONS] icons.json['entity'] and strings.json['entity'] must both be JSON objects"
        )
        return
    missing_plats = sorted(set(strings_entity.keys()) - set(icons_entity.keys()))
    extra_plats = sorted(set(icons_entity.keys()) - set(strings_entity.keys()))
    if missing_plats or extra_plats:
        failures.append(
            "[HASSFEST ICONS] icons.json['entity'] platforms mismatch strings.json['entity']: "
            f"missing={missing_plats}, extra={extra_plats}"
        )
    for platform in sorted(set(strings_entity.keys()) & set(icons_entity.keys())):
        s_plat = strings_entity[platform]
        i_plat = icons_entity[platform]
        if not isinstance(s_plat, dict) or not isinstance(i_plat, dict):
            failures.append(
                f"[HASSFEST ICONS] platform {platform!r} must be a JSON object in both strings.json and icons.json"
            )
            continue
        missing_keys = sorted(set(s_plat.keys()) - set(i_plat.keys()))
        extra_keys = sorted(set(i_plat.keys()) - set(s_plat.keys()))
        if missing_keys or extra_keys:
            failures.append(
                f"[HASSFEST ICONS] icons.json['entity'][{platform!r}] keys mismatch "
                f"strings.json: missing={missing_keys}, extra={extra_keys}"
            )


def _check_icons_json(
    icons_path: Path,
    strings_entity: object,
    failures: list[str],
) -> None:
    if not icons_path.is_file():
        failures.append("[HASSFEST ICONS] custom_components/latter/icons.json is missing")
        return
    try:
        icons_data = json.loads(icons_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        failures.append(f"[HASSFEST ICONS] icons.json failed JSON parse: {exc}")
        return
    if not isinstance(icons_data, dict):
        failures.append("[HASSFEST ICONS] icons.json root must be a JSON object")
    else:
        _check_hassfest_keys(
            icons_data, "custom_components/latter/icons.json", "", failures
        )
        _check_entity_icons_parity(icons_data, strings_entity, failures)
        svc_icons = icons_data.get("services")
        expected_svcs = {
            "notify",
            "intercom_broadcast",
            "set_active_area",
            "set_active_speaker",
            "reset_device",
            "navigate",
            "dump_ble_diagnostics",
        }
        if not isinstance(svc_icons, dict) or not expected_svcs.issubset(svc_icons.keys()):
            failures.append(
                "[HASSFEST ICONS] icons.json['services'] must declare icons for all 7 public services"
            )


_BRAND_PNG_SPECS: Final[tuple[tuple[str, int, int], ...]] = (
    ("icon.png", 256, 256),
    ("icon@2x.png", 512, 512),
    ("dark_icon.png", 256, 256),
    ("dark_icon@2x.png", 512, 512),
)
_PNG_MAGIC: Final = b"\x89PNG\r\n\x1a\n"
_PNG_MIN_HEADER_BYTES: Final = 24
_CANONICAL_EXTRA_ISSUE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "link_ma_player",
        "slot_push_failing",
        "missing_mapped_entity",
        "ble_no_proxies",
        "outdated_firmware",
        "integration_update_recommended",
    }
)


def _check_brand_pngs(latter_dir: Path, failures: list[str]) -> None:
    """Verify brand PNG assets exist, have valid PNG/IHDR headers, and exact dimensions."""
    brand_dir = latter_dir / "brand"
    for fname, exp_w, exp_h in _BRAND_PNG_SPECS:
        fpath = brand_dir / fname
        if not fpath.is_file():
            failures.append(f"[HA BRAND] custom_components/latter/brand/{fname} is missing")
            continue
        raw = fpath.read_bytes()
        if (
            len(raw) < _PNG_MIN_HEADER_BYTES
            or raw[:8] != _PNG_MAGIC
            or raw[12:16] != b"IHDR"
        ):
            failures.append(
                f"[HA BRAND] brand/{fname} is not a valid PNG with IHDR header"
            )
            continue
        width, height = struct.unpack(">II", raw[16:24])
        if (width, height) != (exp_w, exp_h):
            failures.append(
                f"[HA BRAND] brand/{fname} dimensions ({width}x{height}) != "
                f"expected {exp_w}x{exp_h}"
            )


def _parse_services_yaml_fields(
    services_path: Path, failures: list[str]
) -> dict[str, set[str]]:
    """Parse `{service: {field, ...}}` from `services.yaml` and reject duplicate prose keys."""
    svc_fields: dict[str, set[str]] = {}
    cur_svc = ""
    in_fields = False
    for lineno, line in enumerate(
        services_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"^(?:  |      )(name|description):", line):
            failures.append(
                f"[SERVICES SINGLE-OWNER] services.yaml:{lineno} must not duplicate "
                "name/description prose (owned by strings.json)"
            )
            continue
        m_svc = re.match(r"^([a-z_][a-z0-9_]*):\s*$", line)
        if m_svc:
            cur_svc, in_fields = m_svc.group(1), False
            svc_fields[cur_svc] = set()
            continue
        if re.match(r"^  fields:\s*$", line):
            in_fields = True
            continue
        if re.match(r"^  \S", line):
            in_fields = False
            continue
        m_fld = re.match(r"^    ([a-z_][a-z0-9_]*):", line)
        if in_fields and m_fld and cur_svc:
            svc_fields[cur_svc].add(m_fld.group(1))
    return svc_fields


def _check_services_yaml_parity(
    latter_dir: Path, strings_data: dict[str, object], failures: list[str]
) -> None:
    """Verify `services.yaml` has no duplicate prose and matches `strings.json['services']` 1:1."""
    services_path = latter_dir / "services.yaml"
    if not services_path.is_file():
        return
    yaml_fields = _parse_services_yaml_fields(services_path, failures)
    strings_svcs = strings_data.get("services")
    if not isinstance(strings_svcs, dict):
        failures.append("[SERVICES PARITY] strings.json missing 'services' object")
        return
    yaml_names = set(yaml_fields.keys())
    str_names = set(strings_svcs.keys())
    if yaml_names != str_names:
        failures.append(
            "[SERVICES PARITY] services.yaml top-level services mismatch strings.json: "
            f"missing_in_strings={sorted(yaml_names - str_names)}, "
            f"extra_in_strings={sorted(str_names - yaml_names)}"
        )
    for svc in sorted(yaml_names & str_names):
        s_entry = strings_svcs[svc]
        s_fields_obj = s_entry.get("fields") if isinstance(s_entry, dict) else None
        s_fields = set(s_fields_obj.keys()) if isinstance(s_fields_obj, dict) else set()
        if yaml_fields[svc] != s_fields:
            failures.append(
                f"[SERVICES PARITY] services.yaml[{svc!r}] fields mismatch strings.json: "
                f"missing_in_strings={sorted(yaml_fields[svc] - s_fields)}, "
                f"extra_in_strings={sorted(s_fields - yaml_fields[svc])}"
            )


def _check_repair_issues_parity(
    latter_dir: Path, strings_data: dict[str, object], failures: list[str]
) -> None:
    """Verify `strings.json['issues']` matches canonical repair issue keys 1:1."""
    repairs_keys_path = latter_dir / "repairs_keys.py"
    if not repairs_keys_path.is_file():
        failures.append("[REPAIRS PARITY] custom_components/latter/repairs_keys.py is missing")
        return
    consts = _extract_py_str_constants(repairs_keys_path)
    expected = {
        val for name, val in consts.items() if name.startswith("ISSUE_")
    } | set(_CANONICAL_EXTRA_ISSUE_KEYS)
    issues_obj = strings_data.get("issues")
    if not isinstance(issues_obj, dict):
        failures.append("[REPAIRS PARITY] strings.json missing 'issues' object")
        return
    actual = set(issues_obj.keys())
    if actual != expected:
        failures.append(
            "[REPAIRS PARITY] strings.json['issues'] mismatch canonical repair keys: "
            f"missing={sorted(expected - actual)}, extra={sorted(actual - expected)}"
        )


def _check_config_flow_translations(
    latter_dir: Path, strings_data: dict[str, object], failures: list[str]
) -> None:
    """Verify every `config.abort` and `config.error` translation key is referenced in `config_flow.py`."""
    cf_path = latter_dir / "config_flow.py"
    if not cf_path.is_file():
        return
    cf_txt = cf_path.read_text(encoding="utf-8")
    cfg_obj = strings_data.get("config")
    if not isinstance(cfg_obj, dict):
        return
    for section in ("abort", "error"):
        sec_obj = cfg_obj.get(section)
        if not isinstance(sec_obj, dict):
            continue
        failures.extend(
            f"[CONFIG FLOW I18N] strings.json['config'][{section!r}][{key!r}] "
            "is not referenced in config_flow.py"
            for key in sorted(sec_obj.keys())
            if f'"{key}"' not in cf_txt and f"'{key}'" not in cf_txt
        )


def _check_strings_and_icons(latter_dir: Path, failures: list[str]) -> set[str]:
    exception_keys: set[str] = set()
    strings_entity: object = None
    strings_data: dict[str, object] | None = None
    strings_path = latter_dir / "strings.json"
    en_path = latter_dir / "translations" / "en.json"
    if not strings_path.is_file() or not en_path.is_file():
        failures.append("[HA QUALITY] strings.json or translations/en.json missing")
    else:
        s_bytes = strings_path.read_bytes()
        e_bytes = en_path.read_bytes()
        if s_bytes != e_bytes:
            failures.append(
                "[HA QUALITY] strings.json and translations/en.json must be byte-identical"
            )
        s_txt = s_bytes.decode("utf-8", errors="replace")
        m_sq = SINGLE_QUOTED_PLACEHOLDER_RE.search(s_txt)
        if m_sq:
            failures.append(
                f"[HA QUALITY] strings.json contains single-quoted placeholder {m_sq.group(0)}"
            )
        try:
            parsed_strings = json.loads(s_txt)
        except ValueError:
            parsed_strings = None
        if isinstance(parsed_strings, dict):
            strings_data = parsed_strings
            strings_entity = strings_data.get("entity")
            exc_dict = strings_data.get("exceptions")
            if isinstance(exc_dict, dict):
                exception_keys = set(exc_dict.keys())
            _check_hassfest_keys(
                strings_data, "custom_components/latter/strings.json", "", failures
            )

    _check_icons_json(latter_dir / "icons.json", strings_entity, failures)
    _check_brand_pngs(latter_dir, failures)
    if strings_data is not None:
        _check_services_yaml_parity(latter_dir, strings_data, failures)
        _check_repair_issues_parity(latter_dir, strings_data, failures)
        _check_config_flow_translations(latter_dir, strings_data, failures)
    return exception_keys


def check_translations_and_quality(
    root: Path,
    failures: list[str],
) -> tuple[set[str], dict[str, object]]:
    """Check `strings.json`/`en.json`, `icons.json`, `manifest.json`, and `quality_scale.yaml`."""
    latter_dir = root / "custom_components" / "latter"
    exception_keys = _check_strings_and_icons(latter_dir, failures)

    manifest_path = latter_dir / "manifest.json"
    manifest: dict[str, object] = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.is_file()
        else {}
    )
    if (
        manifest.get("integration_type") != "hub"
        or manifest.get("iot_class") != "local_push"
        or manifest.get("single_config_entry") is not True
        or manifest.get("config_flow") is not True
    ):
        failures.append(
            "[HA QUALITY] manifest.json must declare hub, local_push, "
            "single_config_entry, config_flow"
        )

    qscale_path = latter_dir / "quality_scale.yaml"
    if not qscale_path.is_file():
        failures.append("[HA QUALITY] custom_components/latter/quality_scale.yaml is missing")
    else:
        qtxt = qscale_path.read_text(encoding="utf-8")
        req_rules = (
            "action-setup:",
            "common-modules:",
            "config-flow:",
            "diagnostics:",
            "icon-translations:",
            "repair-issues:",
            "runtime-data:",
            "strict-typing: done",
        )
        failures.extend(
            f"[HA QUALITY] quality_scale.yaml missing rule {req_rule!r}"
            for req_rule in req_rules
            if req_rule not in qtxt
        )
        if not re.search(
            r"(?m)^\s*icon-translations:\s*(?:done\b|\r?\n\s+status:\s*done\b)",
            qtxt,
        ):
            failures.append(
                "[HA QUALITY] quality_scale.yaml must mark icon-translations as done"
            )
    if not (latter_dir / "py.typed").is_file():
        failures.append("[HA QUALITY] custom_components/latter/py.typed marker is missing")
    hacs_path = root / "hacs.json"
    if not hacs_path.is_file():
        failures.append("[MARKETPLACE] hacs.json is missing")
    else:
        try:
            hacs_meta = json.loads(hacs_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            failures.append(f"[MARKETPLACE] hacs.json failed JSON parse: {exc}")
        else:
            ha_floor = str(hacs_meta.get("homeassistant") or "")
            m_ver = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", ha_floor)
            if not m_ver or tuple(int(p) for p in m_ver.groups()) < (2026, 12, 4):
                failures.append(
                    f"[MARKETPLACE] hacs.json homeassistant floor ({ha_floor!r}) must be >= 2026.12.4"
                )
            pyproject_path = root / "pyproject.toml"
            if pyproject_path.is_file():
                try:
                    py_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
                    test_deps = py_data.get("dependency-groups", {}).get("test", [])
                    ha_req = next(
                        (
                            str(dep)
                            for dep in test_deps
                            if isinstance(dep, str) and dep.startswith("homeassistant>=")
                        ),
                        "",
                    )
                    if ha_req and ha_req.removeprefix("homeassistant>=") != ha_floor:
                        failures.append(
                            f"[MARKETPLACE] hacs.json homeassistant floor ({ha_floor!r}) != "
                            f"pyproject.toml ({ha_req!r})"
                        )
                except (ValueError, OSError) as exc:
                    failures.append(f"[MARKETPLACE] pyproject.toml parse failed: {exc}")
    return exception_keys, manifest


def _check_sibling_core_lockstep(
    sibling_core: Path,
    ha_ver: str,
    failures: list[str],
) -> None:
    sibling_sys_core = sibling_core / "modules" / "system_core.yaml"
    if sibling_sys_core.is_file():
        m_core = re.search(
            r'(?m)^\s*version:\s*"([^"]+)"',
            sibling_sys_core.read_text(encoding="utf-8"),
        )
        if m_core and m_core.group(1) != ha_ver:
            failures.append(
                f"[VERSION LOCKSTEP] ha-latter ({ha_ver}) != "
                f"esphome-latter-core system_core.yaml ({m_core.group(1)})"
            )

    devices_dir = sibling_core / "devices"
    if devices_dir.is_dir():
        for dev_yaml in sorted(devices_dir.glob("*.yaml")):
            m_dev = re.search(
                r'(?m)^\s*version:\s*"([^"$]+)"',
                dev_yaml.read_text(encoding="utf-8"),
            )
            if m_dev and m_dev.group(1) != ha_ver:
                failures.append(
                    f"[VERSION LOCKSTEP] ha-latter ({ha_ver}) != "
                    f"devices/{dev_yaml.name} ({m_dev.group(1)})"
                )


def _check_version_and_core_rev_lockstep(
    root: Path,
    manifest: dict[str, object],
    failures: list[str],
) -> None:
    const_path = root / "custom_components" / "latter" / "const.py"
    const_txt = const_path.read_text(encoding="utf-8") if const_path.is_file() else ""
    ha_ver = str(manifest.get("version", ""))

    m_const_ver = re.search(r'INTEGRATION_VERSION(?:\s*:\s*[^=]+)?\s*=\s*"([^"]+)"', const_txt)
    const_ver = m_const_ver.group(1) if m_const_ver else None
    if const_ver != ha_ver:
        failures.append(
            f"[VERSION LOCKSTEP] manifest.json ({ha_ver}) != INTEGRATION_VERSION ({const_ver})"
        )

    pyproject_path = root / "pyproject.toml"
    if not pyproject_path.is_file():
        failures.append("[PYPROJECT PARITY] pyproject.toml is missing")
    else:
        pyproj_raw = pyproject_path.read_text(encoding="utf-8")
        if "[tool.mypy]" not in pyproj_raw or "strict = true" not in pyproj_raw:
            failures.append(
                "[HA QUALITY] pyproject.toml missing [tool.mypy] strict = true"
            )
        pdata = tomllib.loads(pyproj_raw)
        proj = pdata.get("project", {})
        pyproj_ver = str(proj.get("version", ""))
        lic = proj.get("license")
        lic_text = lic.get("text") if isinstance(lic, dict) else str(lic or "")
        if pyproj_ver != ha_ver:
            failures.append(
                f"[PYPROJECT PARITY] pyproject.toml ({pyproj_ver}) != manifest.json ({ha_ver})"
            )
        if lic_text != "Apache-2.0":
            failures.append(
                f"[PYPROJECT PARITY] pyproject.toml license is {lic_text!r} "
                "(expected 'Apache-2.0')"
            )

    m_studio = re.search(
        r"(?m)^\s*STUDIO_REV(?:\s*:\s*[^=\r\n]+)?\s*=\s*(\d+)\b", const_txt
    )
    if not m_studio:
        failures.append("[VERSION LOCKSTEP] const.py missing STUDIO_REV")
    elif int(m_studio.group(1)) < MIN_STUDIO_REV_FLOOR:
        failures.append(
            f"[VERSION LOCKSTEP] STUDIO_REV ({m_studio.group(1)}) < "
            f"floor ({MIN_STUDIO_REV_FLOOR})"
        )

    if "MIN_PROTOCOL_REV" not in const_txt or "SUPPORTED_PROTOCOL_REV" not in const_txt:
        failures.append(
            "[VERSION LOCKSTEP] const.py missing MIN_PROTOCOL_REV / SUPPORTED_PROTOCOL_REV"
        )
    else:
        proto_path = root / "custom_components" / "latter" / "protocol_v1.json"
        if proto_path.is_file():
            proto_data = json.loads(proto_path.read_text(encoding="utf-8"))
            p_rev = int(proto_data.get("protocol_rev", 0))
            p_min = int(proto_data.get("min_protocol_rev", 0))
            if p_rev < 1 or p_min < 1 or p_min > p_rev:
                failures.append(
                    f"[VERSION LOCKSTEP] protocol_v1.json invalid protocol_rev={p_rev}, "
                    f"min_protocol_rev={p_min}"
                )
    _check_sibling_core_lockstep(root.parent / "esphome-latter-core", ha_ver, failures)


def _extract_css_blocks(source: str) -> list[str]:
    return [
        m.group(1)
        for m in re.finditer(r"(?:style\.textContent\s*=\s*`|\bcss`)([\s\S]*?)`", source)
    ]


def _strip_host_block(css_text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(css_text)
    while i < n:
        m = re.search(r":host(?:\([^)]*\))?\s*\{", css_text[i:])
        if not m:
            out.append(css_text[i:])
            break
        start = i + m.start()
        out.append(css_text[i:start])
        depth = 0
        j = i + m.end() - 1
        while j < n:
            if css_text[j] == "{":
                depth += 1
            elif css_text[j] == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        i = j
    return "".join(out)


def _check_xhr_in_ts_file(rel: str, stxt: str, failures: list[str]) -> None:
    if rel != XHR_ALLOWED_TS_REL_PATH:
        failures.append(
            f"[STUDIO NO REST] {rel} references XMLHttpRequest outside "
            f"{XHR_ALLOWED_TS_REL_PATH}"
        )
        return

    xhr_news = len(re.findall(r"\bnew\s+XMLHttpRequest\s*\(", stxt))
    open_calls = re.findall(r"\b[a-zA-Z_$][\w$]*\.open\s*\(([^)]*)\)", stxt)
    if xhr_news > 1 or not open_calls:
        failures.append(
            f"[STUDIO NO REST] {rel} must have exactly 1 XMLHttpRequest "
            f"bound to POST {STUDIO_UPLOAD_PATH}"
        )
    for args_raw in open_calls:
        parts = [p.strip() for p in args_raw.split(",")]
        method_ok = bool(parts) and parts[0] in {'"POST"', "'POST'"}
        url_ok = len(parts) >= MIN_OPEN_ARGS and (
            parts[1] in {f'"{STUDIO_UPLOAD_PATH}"', f"'{STUDIO_UPLOAD_PATH}'"}
            or (parts[1] == "UPLOAD_PATH" and f'"{STUDIO_UPLOAD_PATH}"' in stxt)
        )
        if not (method_ok and url_ok):
            failures.append(
                f"[STUDIO NO REST] {rel} opens XHR ({args_raw}) outside "
                f"POST {STUDIO_UPLOAD_PATH}"
            )


def _check_xhr_in_bundle(rel: str, stxt: str, failures: list[str]) -> None:
    if rel != STUDIO_MAIN_BUNDLE_REL_PATH:
        failures.append(
            f"[STUDIO NO REST] {rel} references XMLHttpRequest outside "
            f"{STUDIO_MAIN_BUNDLE_REL_PATH}"
        )
        return

    xhr_news = len(re.findall(r"\bnew\s+XMLHttpRequest\b", stxt))
    has_upload_path = (
        f'"{STUDIO_UPLOAD_PATH}"' in stxt or f"'{STUDIO_UPLOAD_PATH}'" in stxt
    )
    if xhr_news > 1 or not has_upload_path:
        failures.append(
            f"[STUDIO NO REST] {rel} must have at most 1 XMLHttpRequest "
            f"with {STUDIO_UPLOAD_PATH!r} present"
        )


def _check_studio_xhr_and_css(
    root: Path,
    studio_sources: list[Path],
    failures: list[str],
) -> None:
    for sf in studio_sources:
        stxt = sf.read_text(encoding="utf-8")
        rel = sf.relative_to(root).as_posix()
        is_built_bundle = rel.startswith("custom_components/latter/frontend/")
        if re.search(r"\bfetch\s*\(|\bsendBeacon\s*\(|\bnew\s+EventSource\s*\(", stxt):
            failures.append(
                f"[STUDIO NO REST] {rel} uses forbidden fetch/sendBeacon/EventSource; "
                "Studio must use websocket_api (hass.callWS)"
            )
        if "hassTokens" in stxt or "hass-subpage" in stxt or "shadowRoot.querySelector" in stxt:
            failures.append(
                f"[STUDIO INTERNALS] {rel} accesses forbidden HA frontend internals"
            )
        if is_built_bundle:
            if "XMLHttpRequest" in stxt:
                _check_xhr_in_bundle(rel, stxt, failures)
            continue

        if "XMLHttpRequest" in stxt:
            _check_xhr_in_ts_file(rel, stxt, failures)
        failures.extend(
            f"[STUDIO INLINE STYLES] {rel} uses non-token inline style: "
            f"{bad_style.group(0)[:60]}"
            for bad_style in re.finditer(r'\bstyle="(?!\s*--|\s*\$\{)[^"]+"', stxt)
        )
        for css_block in _extract_css_blocks(stxt):
            css_no_comments = re.sub(r"/\*[\s\S]*?\*/", "", css_block)
            body_css = _strip_host_block(css_no_comments)
            if re.search(r"\bfont-size\s*:\s*(?!var\(|inherit\b|100%\b)", body_css):
                failures.append(f"[STUDIO TOKENS] {rel} uses literal font-size outside :host")
            if re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\s*\(", body_css):
                failures.append(f"[STUDIO TOKENS] {rel} uses color literal outside :host")


def _check_brotli_sibling(
    root: Path,
    js_bundle: Path,
    raw_bytes: bytes,
    failures: list[str],
) -> None:
    br_sibling = js_bundle.with_name(f"{js_bundle.name}.br")
    rel_br = br_sibling.relative_to(root).as_posix()
    if not br_sibling.is_file():
        failures.append(f"[STUDIO BROTLI] {rel_br} is missing")
        return
    br_bytes = br_sibling.read_bytes()
    if not (0 < len(br_bytes) < len(raw_bytes)):
        failures.append(
            f"[STUDIO BROTLI] {rel_br} size ({len(br_bytes)}) must satisfy "
            f"0 < len(br) < len(raw) ({len(raw_bytes)})"
        )
        return
    if importlib.util.find_spec("brotli") is not None:
        brotli_mod = importlib.import_module("brotli")
        brotli_err = getattr(brotli_mod, "error", OSError)
        try:
            decompressed_br = brotli_mod.decompress(br_bytes)
        except (brotli_err, OSError, ValueError) as exc:
            failures.append(f"[STUDIO BROTLI] {rel_br} invalid brotli archive: {exc}")
        else:
            if decompressed_br != raw_bytes:
                failures.append(
                    f"[STUDIO BROTLI] {rel_br} does not match {js_bundle.name} byte-for-byte"
                )


_GZIP_HEADER_LEN: Final = 10
_GZIP_OS_UNIX: Final = 0x03


def _check_gzip_sibling(
    root: Path,
    js_bundle: Path,
    raw_bytes: bytes,
    failures: list[str],
) -> None:
    gz_sibling = js_bundle.with_name(f"{js_bundle.name}.gz")
    rel_gz = gz_sibling.relative_to(root).as_posix()
    if not gz_sibling.is_file():
        failures.append(f"[STUDIO GZIP] {rel_gz} is missing")
        return
    gz_bytes = gz_sibling.read_bytes()
    if len(gz_bytes) < _GZIP_HEADER_LEN:
        failures.append(f"[STUDIO GZIP] {rel_gz} has truncated gzip header")
        return
    if gz_bytes[4:8] != b"\x00\x00\x00\x00":
        failures.append(f"[STUDIO GZIP] {rel_gz} must use deterministic mtime == 0")
    if gz_bytes[9] != _GZIP_OS_UNIX:
        failures.append(
            f"[STUDIO GZIP] {rel_gz} must use deterministic OS byte 0x03 "
            f"(got 0x{gz_bytes[9]:02x})"
        )
    try:
        decompressed = gzip.decompress(gz_bytes)
    except OSError as exc:
        failures.append(f"[STUDIO GZIP] {rel_gz} invalid gzip archive: {exc}")
    else:
        if decompressed != raw_bytes:
            failures.append(
                f"[STUDIO GZIP] {rel_gz} does not match {js_bundle.name} byte-for-byte"
            )


def _check_studio_bundles_and_gzip(
    root: Path,
    studio_js: Path,
    studio_mdi_js: Path,
    studio_icons_js: Path,
    studio_en_json: Path,
    failures: list[str],
) -> None:
    if not studio_js.is_file():
        failures.append("[STUDIO] custom_components/latter/frontend/latter-studio.js missing")
    if not studio_mdi_js.is_file() or studio_mdi_js.stat().st_size == 0:
        failures.append(
            "[STUDIO] custom_components/latter/frontend/latter-studio-mdi.js missing or empty"
        )
    if not studio_icons_js.is_file() or studio_icons_js.stat().st_size == 0:
        failures.append(
            "[STUDIO] custom_components/latter/frontend/latter-icons.js missing or empty"
        )
    if not studio_en_json.is_file():
        failures.append("[STUDIO I18N] studio/locales/en.json is missing")
    else:
        en_locale = json.loads(studio_en_json.read_text(encoding="utf-8"))
        if not isinstance(en_locale, dict) or not en_locale:
            failures.append("[STUDIO I18N] studio/locales/en.json must be a non-empty object")

    for js_bundle in (studio_js, studio_mdi_js, studio_icons_js):
        if not js_bundle.is_file():
            continue
        raw_bytes = js_bundle.read_bytes()
        _check_gzip_sibling(root, js_bundle, raw_bytes, failures)
        _check_brotli_sibling(root, js_bundle, raw_bytes, failures)


def _check_studio_artifacts(root: Path, failures: list[str]) -> None:
    latter_dir = root / "custom_components" / "latter"
    studio_dir = latter_dir / "studio"
    studio_doc = root / "docs" / "studio-design.md"
    studio_js = latter_dir / "frontend" / "latter-studio.js"
    studio_mdi_js = latter_dir / "frontend" / "latter-studio-mdi.js"
    studio_icons_js = latter_dir / "frontend" / "latter-icons.js"
    studio_en_json = studio_dir / "locales" / "en.json"

    if not studio_doc.is_file():
        failures.append("[STUDIO DESIGN DOC] docs/studio-design.md is missing")
    else:
        doc_txt = studio_doc.read_text(encoding="utf-8")
        markers = ("[STUDIO TOKENS]", "[STUDIO INLINE STYLES]", "## Decision log", "D-001")
        failures.extend(
            f"[STUDIO DESIGN DOC] docs/studio-design.md missing {marker!r}"
            for marker in markers
            if marker not in doc_txt
        )

    py_files = sorted(studio_dir.glob("*.py")) if studio_dir.is_dir() else []
    failures.extend(
        f"[STUDIO NO REST] studio/{s_py.name} defines HomeAssistantView "
        "(Studio uses websocket_api only)"
        for s_py in py_files
        if "HomeAssistantView" in s_py.read_text(encoding="utf-8")
    )

    panel_py = studio_dir / "panel.py"
    if not panel_py.is_file():
        failures.append("[STUDIO] custom_components/latter/studio/panel.py is missing")
    else:
        p_txt = panel_py.read_text(encoding="utf-8")
        if "/latter_static" in p_txt or re.search(
            r"StaticPathConfig\(\s*STATIC_URL_PREFIX\s*,", p_txt
        ):
            failures.append(
                "[STUDIO NO REST] studio/panel.py must mount only versioned "
                "static prefix (/latter_ui_<ver>)"
            )

    _check_studio_bundles_and_gzip(
        root, studio_js, studio_mdi_js, studio_icons_js, studio_en_json, failures
    )

    studio_sources = [p for p in (studio_js, studio_mdi_js) if p.is_file()]
    frontend_src_dir = root / "frontend_src" / "src"
    if frontend_src_dir.is_dir():
        studio_sources.extend(
            p
            for p in iter_repo_files(frontend_src_dir)
            if p.suffix == ".ts" and not p.name.endswith(".d.ts")
        )
    _check_studio_xhr_and_css(root, studio_sources, failures)


def _collect_latter_ast_exports(
    root: Path,
) -> tuple[dict[str, set[str]], dict[tuple[str, str], tuple[set[str], bool]]]:
    """Collect module-level exported names and function signatures across `custom_components/latter/`."""
    comp = root / "custom_components" / "latter"
    exports: dict[str, set[str]] = {}
    funcs: dict[tuple[str, str], tuple[set[str], bool]] = {}
    for py in sorted(comp.rglob("*.py")):
        if any(part in SKIP_DIRS for part in py.parts):
            continue
        parts = list(py.relative_to(root).with_suffix("").parts)
        mod = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
        names: set[str] = set()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.add(node.name)
                allowed = {a.arg for a in (*node.args.args, *node.args.kwonlyargs)}
                funcs[(mod, node.name)] = (allowed, node.args.kwarg is not None)
            elif isinstance(node, ast.ClassDef):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                names.update(t.id for t in node.targets if isinstance(t, ast.Name))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
            elif isinstance(node, ast.ImportFrom):
                names.update(a.asname or a.name for a in node.names)
            elif isinstance(node, ast.Import):
                names.update(a.asname or a.name.split(".")[0] for a in node.names)
        exports[mod] = names
    return exports, funcs


def _scan_test_file_ast_contracts(
    trel: str,
    tree: ast.Module,
    exports: dict[str, set[str]],
    funcs: dict[tuple[str, str], tuple[set[str], bool]],
    failures: list[str],
) -> None:
    """Validate test imports, patches, module attributes, and imported-function kwargs via AST."""
    mod_alias: dict[str, str] = {}
    func_alias: dict[str, tuple[str, str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("custom_components.latter"):
            if node.module not in exports:
                failures.append(f"[TEST AST CONTRACTS] {trel}:{node.lineno} imports unknown module {node.module}")
                continue
            for a in node.names:
                local = a.asname or a.name
                sub = f"{node.module}.{a.name}"
                if sub in exports:
                    mod_alias[local] = sub
                elif a.name != "*" and a.name not in exports[node.module]:
                    failures.append(
                        f"[TEST AST CONTRACTS] {trel}:{node.lineno} imports missing symbol {node.module}.{a.name}"
                    )
                elif (node.module, a.name) in funcs:
                    func_alias[local] = (node.module, a.name)
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name in exports and a.asname:
                    mod_alias[a.asname] = a.name

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            _check_test_call_ast_contract(trel, node, exports, funcs, mod_alias, func_alias, failures)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in mod_alias:
            m = mod_alias[node.value.id]
            if not (node.attr.startswith("__") and node.attr.endswith("__")) and node.attr not in exports[m]:
                failures.append(f"[TEST AST CONTRACTS] {trel}:{node.lineno} references missing {m}.{node.attr}")


def _check_test_call_ast_contract(
    trel: str,
    node: ast.Call,
    exports: dict[str, set[str]],
    funcs: dict[tuple[str, str], tuple[set[str], bool]],
    mod_alias: dict[str, str],
    func_alias: dict[str, tuple[str, str]],
    failures: list[str],
) -> None:
    fn = node.func
    fn_name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
    if (
        fn_name == "patch"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and isinstance(node.args[0].value, str)
    ):
        target = node.args[0].value
        if target.startswith("custom_components.latter.") and "." in target:
            mod_part, attr = target.rsplit(".", 1)
            if mod_part in exports and attr not in exports[mod_part]:
                failures.append(f"[TEST AST CONTRACTS] {trel}:{node.lineno} patches missing {mod_part}.{attr}")
    elif (
        fn_name == "setattr"
        and len(node.args) >= 2
        and isinstance(node.args[0], ast.Name)
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
    ):
        m = mod_alias.get(node.args[0].id)
        attr = node.args[1].value
        if m and not (attr.startswith("__") and attr.endswith("__")) and attr not in exports[m]:
            failures.append(f"[TEST AST CONTRACTS] {trel}:{node.lineno} setattr target missing {m}.{attr}")
    elif isinstance(fn, ast.Name) and fn.id in func_alias:
        allowed, has_kw = funcs[func_alias[fn.id]]
        if not has_kw:
            failures.extend(
                f"[TEST AST CONTRACTS] {trel}:{node.lineno} passes invalid kwarg {kw.arg!r} to {fn.id}()"
                for kw in node.keywords
                if kw.arg and kw.arg not in allowed
            )


def _check_tests_ast_contracts(root: Path, failures: list[str]) -> None:
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return
    exports, funcs = _collect_latter_ast_exports(root)
    for tf in sorted(tests_dir.rglob("*.py")):
        if any(part in SKIP_DIRS for part in tf.parts):
            continue
        trel = tf.relative_to(root).as_posix()
        tree = ast.parse(tf.read_text(encoding="utf-8"), filename=trel)
        _scan_test_file_ast_contracts(trel, tree, exports, funcs, failures)


def _check_tests_and_frontend_build(root: Path, failures: list[str]) -> None:
    failures.extend(
        f"[ZERO MOCK SHIMS] Retired mock shim must never return: {shim}"
        for shim in BANNED_MOCK_SHIMS
        if (root / shim).exists()
    )
    tests_dir = root / "tests"
    if tests_dir.is_dir():
        for tf in sorted(tests_dir.rglob("*.py")):
            if any(part in SKIP_DIRS for part in tf.parts):
                continue
            ttxt = tf.read_text(encoding="utf-8")
            trel = tf.relative_to(root).as_posix()
            if re.search(r"monkeypatch\.setattr\(\s*['\"][^'\"]*\.time\.monotonic['\"]", ttxt):
                failures.append(
                    f"[TEST CLOCK SAFETY] {trel} patches module.time.monotonic; "
                    "inject a per-instance clock instead"
                )
            if re.search(
                r"anchor\s*=\s*\d+(?:\.\d+)?\s*\n\s*monkeypatch\.setattr\(\s*time\s*,\s*['\"]monotonic['\"]",
                ttxt,
            ):
                failures.append(
                    f"[TEST CLOCK SAFETY] {trel} rewinds time.monotonic to a fixed literal; "
                    "anchor from real time.monotonic()"
                )
    _check_tests_ast_contracts(root, failures)

    frontend_src_dir = root / "frontend_src"
    if os.environ.get("LATTER_VERIFY_FAST") == "1" or not (frontend_src_dir / "build.mjs").is_file():
        return

    proto_test = root / "tests" / "test_protocol_usage.py"
    if proto_test.is_file():
        proc_proto = _run_trusted_cmd(
            [sys.executable, "-m", "unittest", "tests/test_protocol_usage.py"],
            root,
        )
        if proc_proto.returncode != 0:
            detail = "\n    ".join(
                p.strip() for p in (proc_proto.stdout, proc_proto.stderr) if p and p.strip()
            )
            failures.append(
                f"[PROTOCOL USAGE TEST] tests/test_protocol_usage.py failed:\n    {detail}"
            )

    node_bin = shutil.which("node")
    npm_bin = shutil.which("npm")
    if not node_bin:
        failures.append("[STUDIO BUILD] 'node' binary not found in PATH")
    else:
        build_proc = _run_trusted_cmd(
            [node_bin, "--no-warnings", "frontend_src/build.mjs", "--check", "--typecheck"],
            root,
        )
        if build_proc.returncode != 0:
            detail = "\n    ".join(
                p.strip() for p in (build_proc.stdout, build_proc.stderr) if p and p.strip()
            )
            failures.append(f"[STUDIO BUILD] frontend_src/build.mjs --check failed:\n    {detail}")

    if not npm_bin:
        failures.append("[STUDIO TESTS] 'npm' binary not found in PATH")
    else:
        test_proc = _run_trusted_cmd([npm_bin, "--prefix", "frontend_src", "test"], root)
        if test_proc.returncode != 0:
            detail = "\n    ".join(
                p.strip() for p in (test_proc.stdout, test_proc.stderr) if p and p.strip()
            )
            failures.append(
                f"[STUDIO TESTS] npm --prefix frontend_src test failed:\n    {detail}"
            )


def _extract_py_str_constants(path: Path) -> dict[str, str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    out: dict[str, str] = {}
    for node in tree.body:
        target_name: str | None = None
        val_node: ast.expr | None = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            val_node = node.value
        elif (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            target_name = node.targets[0].id
            val_node = node.value
        if (
            target_name
            and isinstance(val_node, ast.Constant)
            and isinstance(val_node.value, str)
        ):
            out[target_name] = val_node.value
    return out


def _extract_py_group_non_pref_keys(
    device_groups_py: Path,
    const_map: dict[str, str],
) -> dict[str, list[str]]:
    tree = ast.parse(device_groups_py.read_text(encoding="utf-8"), filename=str(device_groups_py))
    wanted = {
        "GROUP_DISPLAY_DEVICE_KEYS",
        "GROUP_INTERFACE_NON_PREF_KEYS",
    }
    found: dict[str, list[str]] = {}
    for node in tree.body:
        target_name: str | None = None
        val_node: ast.expr | None = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            val_node = node.value
        elif (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            target_name = node.targets[0].id
            val_node = node.value
        if target_name not in wanted or not isinstance(val_node, (ast.Tuple, ast.List)):
            continue
        keys: list[str] = []
        for elt in val_node.elts:
            if isinstance(elt, ast.Name) and elt.id in const_map:
                keys.append(const_map[elt.id])
            elif isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                keys.append(elt.value)
        found[target_name] = keys
    return found


def _extract_ts_string_array(ts_text: str, export_name: str) -> list[str] | None:
    m = re.search(
        rf"export\s+const\s+{re.escape(export_name)}\b[^=]*=\s*\[([\s\S]*?)\]\s*;",
        ts_text,
    )
    if not m:
        return None
    return re.findall(r"""["']([^"']+)["']""", m.group(1))


def _extract_ast_dict_str_keys(py_path: Path, var_name: str) -> set[str] | None:
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    for node in tree.body:
        target_name: str | None = None
        val_node: ast.expr | None = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            val_node = node.value
        elif (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            target_name = node.targets[0].id
            val_node = node.value
        if target_name != var_name:
            continue
        if not isinstance(val_node, ast.Dict):
            return None
        return {
            k.value
            for k in val_node.keys
            if isinstance(k, ast.Constant) and isinstance(k.value, str)
        }
    return None


def _extract_domain_dict_tables(domains_dir: Path) -> dict[str, set[str]]:
    """Extract literal-key dicts from `studio/domains/*.py`, resolving `**SPREAD` refs."""
    tables: dict[str, set[str]] = {}
    spread_defs: list[tuple[str, list[str], set[str]]] = []
    for py_path in sorted(domains_dir.glob("*.py")):
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=py_path.name)
        for node in tree.body:
            target_name: str | None = None
            val_node: ast.expr | None = None
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                target_name = node.target.id
                val_node = node.value
            elif (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                target_name = node.targets[0].id
                val_node = node.value
            if target_name is None or not isinstance(val_node, ast.Dict):
                continue
            lit_keys: set[str] = set()
            spreads: list[str] = []
            for k, v in zip(val_node.keys, val_node.values, strict=True):
                if k is None and isinstance(v, ast.Name):
                    spreads.append(v.id)
                elif isinstance(k, ast.Constant) and isinstance(k.value, str):
                    lit_keys.add(k.value)
            if spreads:
                spread_defs.append((target_name, spreads, lit_keys))
            elif lit_keys or target_name.endswith(("_HANDLERS", "_SCHEMAS")):
                tables[target_name] = lit_keys
    # Resolve spread tables (at most 3 passes for nested ALL_ <- SYSTEM_/DEVICE_/LIFECYCLE_ <- DOMAIN_)
    for _ in range(3):
        for name, spreads, lit_keys in spread_defs:
            merged = set(lit_keys)
            for ref in spreads:
                merged |= tables.get(ref, set())
            tables[name] = merged
    return tables


def _check_domain_command_table_parity(
    tables: dict[str, set[str]],
    table_names: tuple[str, str],
    expected: set[str],
    contract_label: str,
    failures: list[str],
) -> None:
    for var_name in table_names:
        found = tables.get(var_name)
        if found is None:
            failures.append(f"[STUDIO COMMANDS] studio/domains/ missing dict {var_name}")
            continue
        if found != expected:
            failures.append(
                f"[STUDIO COMMANDS] studio/domains:{var_name} keys != "
                f"studio_contract[{contract_label!r}] "
                f"(missing={sorted(expected - found)}, extra={sorted(found - expected)})"
            )


def _check_studio_commands(root: Path, failures: list[str]) -> None:
    latter_dir = root / "custom_components" / "latter"
    contract_path = latter_dir / "studio_contract.json"
    if not contract_path.is_file():
        failures.append("[STUDIO COMMANDS] studio_contract.json is missing")
        return
    contract_data = json.loads(contract_path.read_text(encoding="utf-8"))
    sc = contract_data.get("studio_contract")
    if not isinstance(sc, dict):
        failures.append("[STUDIO COMMANDS] studio_contract.json missing studio_contract object")
        return
    sys_cmds = {str(c) for c in sc.get("system_commands", ())}
    dev_cmds = {str(c) for c in sc.get("device_commands", ())}
    life_cmds = {str(c) for c in sc.get("lifecycle_commands", ())}
    policy_cmds = {str(c) for c in (sc.get("command_policies") or {})}
    allowed_actions = [str(a) for a in sc.get("allowed_device_actions", ())]

    domains_dir = latter_dir / "studio" / "domains"
    if not domains_dir.is_dir():
        failures.append("[STUDIO COMMANDS] Missing studio/domains/ package")
        return
    tables = _extract_domain_dict_tables(domains_dir)

    _check_domain_command_table_parity(
        tables,
        ("SYSTEM_COMMAND_HANDLERS", "SYSTEM_COMMAND_SCHEMAS"),
        sys_cmds,
        "system_commands",
        failures,
    )
    _check_domain_command_table_parity(
        tables,
        ("DEVICE_COMMAND_HANDLERS", "DEVICE_COMMAND_SCHEMAS"),
        dev_cmds,
        "device_commands",
        failures,
    )
    _check_domain_command_table_parity(
        tables,
        ("LIFECYCLE_COMMAND_HANDLERS", "LIFECYCLE_COMMAND_SCHEMAS"),
        life_cmds,
        "lifecycle_commands",
        failures,
    )
    _check_domain_command_table_parity(
        tables,
        ("ALL_COMMAND_HANDLERS", "ALL_COMMAND_SCHEMAS"),
        policy_cmds,
        "command_policies",
        failures,
    )

    frontend_src_dir = root / "frontend_src" / "src"
    if frontend_src_dir.is_dir():
        ts_sources = "\n".join(
            p.read_text(encoding="utf-8")
            for p in iter_repo_files(frontend_src_dir)
            if p.suffix == ".ts"
            and not p.name.endswith(".d.ts")
            and p.name != "protocol-schema.ts"
        )
        missing_ts = [
            cmd
            for cmd in sorted(sys_cmds | dev_cmds)
            if f'"{cmd}"' not in ts_sources and f"'{cmd}'" not in ts_sources
        ]
        if missing_ts:
            failures.append(
                "[STUDIO COMMANDS] WS commands missing from frontend_src/src/**/*.ts: "
                f"{missing_ts}"
            )

    sync_cpp = (
        root.parent
        / "esphome-latter-core"
        / "components"
        / "latter_core"
        / "device_sync_controllers.cpp"
    )
    if sync_cpp.is_file():
        cpp_txt = sync_cpp.read_text(encoding="utf-8")
        missing_verbs = [v for v in allowed_actions if f'"{v}"' not in cpp_txt]
        if missing_verbs:
            failures.append(
                "[STUDIO COMMANDS] allowed_device_actions verbs missing from "
                f"esphome-latter-core device_sync_controllers.cpp: {missing_verbs}"
            )


def _extract_ts_wake_word_keys(schema_text: str) -> tuple[list[str], list[str]] | None:
    m = re.search(
        r"export\s+const\s+WAKE_WORD_PRESETS_CATALOG\b[^=]*=\s*\[([\s\S]*?)\]\s*;",
        schema_text,
    )
    if not m:
        return None
    block = m.group(1)
    sens_keys = re.findall(r"""\bsensKey\s*:\s*["']([^"']+)["']""", block)
    cutoff_keys = re.findall(r"""\bcutoffKey\s*:\s*["']([^"']+)["']""", block)
    return sens_keys, cutoff_keys


def _check_wake_word_models_parity(
    root: Path, ts_text: str, failures: list[str]
) -> None:
    proto_path = root / "custom_components" / "latter" / "protocol_v1.json"
    schema_path = root / "frontend_src" / "src" / "protocol-schema.ts"
    if not proto_path.is_file():
        failures.append("[STUDIO PARITY] protocol_v1.json is missing")
        return
    if not schema_path.is_file():
        failures.append("[STUDIO PARITY] protocol-schema.ts is missing")
        return
    if not re.search(
        r"export\s+const\s+WAKE_WORD_MODELS\b[^=]*=\s*WAKE_WORD_PRESETS_CATALOG\.map\(",
        ts_text,
    ):
        failures.append(
            "[STUDIO PARITY] constants.ts must derive WAKE_WORD_MODELS from WAKE_WORD_PRESETS_CATALOG"
        )
        return
    extracted = _extract_ts_wake_word_keys(schema_path.read_text(encoding="utf-8"))
    if extracted is None:
        failures.append("[STUDIO PARITY] protocol-schema.ts missing WAKE_WORD_PRESETS_CATALOG")
        return
    ts_sens, ts_cutoffs = extracted
    proto_data = json.loads(proto_path.read_text(encoding="utf-8"))
    specs = proto_data.get("device_pref_specs", ())
    proto_sens = [
        str(s["key"])
        for s in specs
        if isinstance(s, dict) and str(s.get("key", "")).startswith("ww_sens_")
    ]
    proto_cutoffs = [
        str(s["key"])
        for s in specs
        if isinstance(s, dict) and str(s.get("key", "")).startswith("ww_cutoff_")
    ]
    if ts_sens != proto_sens:
        failures.append(
            f"[STUDIO PARITY] WAKE_WORD_MODELS sensKey ({ts_sens}) != "
            f"protocol_v1.json ww_sens_* ({proto_sens})"
        )
    if ts_cutoffs != proto_cutoffs:
        failures.append(
            f"[STUDIO PARITY] WAKE_WORD_MODELS cutoffKey ({ts_cutoffs}) != "
            f"protocol_v1.json ww_cutoff_* ({proto_cutoffs})"
        )


def _check_shortcut_domain_actions_parity(
    root: Path, failures: list[str]
) -> None:
    contract_path = root / "custom_components" / "latter" / "studio_contract.json"
    schema_ts_path = root / "frontend_src" / "src" / "protocol-schema.ts"
    if not (contract_path.is_file() and schema_ts_path.is_file()):
        return
    contract_actions = json.loads(contract_path.read_text(encoding="utf-8")).get(
        "shortcut_domain_actions"
    )
    ts_txt = schema_ts_path.read_text(encoding="utf-8")
    m = re.search(
        r"export\s+const\s+SHORTCUT_DOMAIN_ACTIONS\b[^=]*=\s*(\{[\s\S]*?\});",
        ts_txt,
    )
    if not isinstance(contract_actions, dict) or not m:
        failures.append(
            "[STUDIO PARITY] Missing shortcut_domain_actions in studio_contract.json or protocol-schema.ts"
        )
        return
    try:
        ts_actions = json.loads(re.sub(r",(\s*[}\]])", r"\1", m.group(1)))
    except ValueError as exc:
        failures.append(
            f"[STUDIO PARITY] Failed to parse SHORTCUT_DOMAIN_ACTIONS in protocol-schema.ts: {exc}"
        )
        return
    if ts_actions != contract_actions:
        failures.append(
            "[STUDIO PARITY] SHORTCUT_DOMAIN_ACTIONS mismatch between "
            "studio_contract.json and protocol-schema.ts"
        )


def _check_rpc_services_doc_parity(
    root: Path, const_map: dict[str, str], failures: list[str]
) -> None:
    services_md = root / "docs" / "reference" / "services.md"
    if not services_md.is_file():
        failures.append("[RPC DOCS] docs/reference/services.md is missing")
        return
    doc_txt = services_md.read_text(encoding="utf-8")
    rpc_methods = sorted(
        val for name, val in const_map.items() if name.startswith("RPC_")
    )
    missing = [m for m in rpc_methods if f"`{m}`" not in doc_txt]
    if missing:
        failures.append(
            f"[RPC DOCS] docs/reference/services.md missing ALL_RPC_METHODS: {missing}"
        )


def _check_studio_parity(root: Path, failures: list[str]) -> None:
    const_py = root / "custom_components" / "latter" / "const.py"
    groups_py = root / "custom_components" / "latter" / "groups" / "device_groups.py"
    constants_ts = root / "frontend_src" / "src" / "constants.ts"
    if not (const_py.is_file() and groups_py.is_file() and constants_ts.is_file()):
        failures.append("[STUDIO PARITY] Missing const.py, device_groups.py, or constants.ts")
        return

    const_map = _extract_py_str_constants(const_py)
    py_groups = _extract_py_group_non_pref_keys(groups_py, const_map)
    ts_text = constants_ts.read_text(encoding="utf-8")

    pairs = (
        ("GROUP_DISPLAY_DEVICE_KEYS", "GROUP_DISPLAY_NON_PREF_KEYS"),
        ("GROUP_INTERFACE_NON_PREF_KEYS", "GROUP_INTERFACE_NON_PREF_KEYS"),
    )
    for py_name, ts_name in pairs:
        py_keys = py_groups.get(py_name)
        ts_keys = _extract_ts_string_array(ts_text, ts_name)
        if py_keys is None or ts_keys is None:
            failures.append(
                f"[STUDIO PARITY] Missing {py_name} or {ts_name} for parity check"
            )
            continue
        if py_keys != ts_keys:
            failures.append(
                f"[STUDIO PARITY] Parity mismatch between device_groups.py:{py_name} "
                f"({py_keys}) and constants.ts:{ts_name} ({ts_keys})"
            )
    _check_wake_word_models_parity(root, ts_text, failures)
    _check_shortcut_domain_actions_parity(root, failures)
    _check_rpc_services_doc_parity(root, const_map, failures)


def _check_studio_schema_generator(root: Path, failures: list[str]) -> None:
    gen_script = root / "tools" / "gen_studio_schema.py"
    if not gen_script.is_file():
        failures.append("[STUDIO SCHEMA] tools/gen_studio_schema.py is missing")
        return
    proc = _run_trusted_cmd([sys.executable, str(gen_script), "--check"], root)
    if proc.returncode != 0:
        detail = "\n    ".join(
            p.strip() for p in (proc.stdout, proc.stderr) if p and p.strip()
        )
        failures.append(
            f"[STUDIO SCHEMA DRIFT] tools/gen_studio_schema.py --check failed:\n    {detail}"
        )


def _scan_workflow_job_timeouts(wf_rel: str, wf_txt: str, failures: list[str]) -> None:
    in_jobs = False
    cur_job: str | None = None
    cur_ok = False

    def _flush() -> None:
        if cur_job is not None and not cur_ok:
            failures.append(
                f"[CI TIMEOUT] {wf_rel} job {cur_job!r} must declare timeout-minutes (1..{WORKFLOW_JOB_TIMEOUT_MAX_MIN})"
            )

    for raw_line in wf_txt.splitlines():
        line = raw_line.split(" #", 1)[0] if " #" in raw_line else raw_line
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            _flush()
            cur_job, cur_ok, in_jobs = None, False, (stripped == "jobs:")
            continue
        if not in_jobs:
            continue
        if indent == 2 and (m_job := re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)):
            _flush()
            cur_job, cur_ok = m_job.group(1), False
        elif indent == 4 and cur_job is not None and (m_to := re.match(r"^    timeout-minutes:\s*([1-9]\d*)\s*$", line)):
            cur_ok = cur_ok or (1 <= int(m_to.group(1)) <= WORKFLOW_JOB_TIMEOUT_MAX_MIN)
    _flush()


def _check_workflow_security_and_timeouts(wf_rel: str, wf_txt: str, failures: list[str]) -> None:
    if not re.search(r"(?m)^permissions:\s*\n\s+contents:\s*read\b", wf_txt):
        failures.append(
            f"[CI PERMISSIONS] {wf_rel} must set workflow-level `permissions: contents: read`"
        )
    for line_no, raw_ln in enumerate(wf_txt.splitlines(), 1):
        m_uses = re.match(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", raw_ln)
        if not m_uses:
            continue
        ref = m_uses.group(1)
        if ref.startswith("docker://"):
            if not re.search(r"@sha256:[0-9a-f]{64}$", ref):
                failures.append(
                    f"[CI SHA PIN] {wf_rel}:{line_no} unpinned docker image {ref!r}"
                )
        elif not re.search(r"@[0-9a-f]{40}$", ref):
            failures.append(
                f"[CI SHA PIN] {wf_rel}:{line_no} unpinned GitHub Action {ref!r}"
            )


def _check_workflow_job_timeouts(root: Path, failures: list[str]) -> None:
    wf_dir = root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return
    for wf_path in sorted(wf_dir.glob("*.yml")):
        wf_rel = wf_path.relative_to(root).as_posix()
        wf_txt = wf_path.read_text(encoding="utf-8")
        _check_workflow_security_and_timeouts(wf_rel, wf_txt, failures)
        _scan_workflow_job_timeouts(wf_rel, wf_txt, failures)


def check_repo_meta_and_studio(
    root: Path,
    manifest: dict[str, object],
    failures: list[str],
) -> None:
    """Run lockstep, workflow gate, Studio, test-clock, and frontend build checks."""
    _check_version_and_core_rev_lockstep(root, manifest, failures)
    _check_studio_schema_generator(root, failures)
    _check_studio_commands(root, failures)
    _check_studio_parity(root, failures)
    val_yml_path = root / ".github" / "workflows" / "validate.yml"
    val_yml = val_yml_path.read_text(encoding="utf-8") if val_yml_path.is_file() else ""
    if "\n  promote:" not in val_yml or "refs/heads/main" not in val_yml:
        failures.append(
            "[DEV GATE] .github/workflows/validate.yml must fast-forward main from promote job"
        )
    _check_workflow_job_timeouts(root, failures)
    _check_studio_artifacts(root, failures)
    _check_tests_and_frontend_build(root, failures)
