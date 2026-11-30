from __future__ import annotations

import csv
import io
import json
import logging
import shutil
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from urllib.parse import urlsplit

import requests

from config import DEFAULT_SERVERS_FILE, SERVERS_FILE, atomic_write_text

LOGGER = logging.getLogger(__name__)

SERVER_FIELDS: tuple[str, ...] = (
    "id",
    "host",
    "region",
    "description",
    "test_url",
    "protocol",
    "enabled",
    "source",
)

STEAM_USER_AGENT = "SteamDownloadSpeedTester/1.0 (public benchmark utility)"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True, slots=True)
class Server:

    id: str
    host: str
    region: str = ""
    description: str = ""
    test_url: str = ""
    protocol: str = "https"
    enabled: bool = True
    source: str = "builtin"

    @property
    def dedupe_key(self) -> tuple[str, str, str]:
        return (
            self.region.strip().lower(),
            _normalise_host(self.host),
            self.test_url.strip(),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "Server":
        host = _normalise_host(str(payload.get("host", "")))
        if not host:
            raise ValueError("Поле host обязательно")

        test_url = str(payload.get("test_url") or "").strip()
        parsed = urlsplit(test_url) if test_url else None
        protocol = str(payload.get("protocol") or (parsed.scheme if parsed else "https")).strip().lower()
        if not protocol:
            protocol = "https"

        raw_id = str(payload.get("id") or "").strip()
        region = str(payload.get("region") or "").strip()
        server_id = raw_id or uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"steam-speed-tester|{region}|{host}|{test_url}",
        ).hex

        enabled = _to_bool(payload.get("enabled", True))
        server = cls(
            id=server_id,
            host=host,
            region=region,
            description=str(payload.get("description") or "").strip(),
            test_url=test_url,
            protocol=protocol,
            enabled=enabled,
            source=str(payload.get("source") or "imported").strip(),
        )
        server.validate()
        return server

    def validate(self) -> None:
        if not self.id:
            raise ValueError("ID сервера не может быть пустым")
        if not self.host or any(ch.isspace() for ch in self.host):
            raise ValueError(f"Некорректный хост: {self.host!r}")
        if "://" in self.host or "/" in self.host:
            raise ValueError("В поле host укажите только имя хоста или IP, без схемы и пути")
        if self.test_url:
            parsed = urlsplit(self.test_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("test_url должен быть абсолютным HTTP(S)-URL или пустым")


@dataclass(frozen=True, slots=True)
class SteamRegion:

    id: str
    name: str
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "SteamRegion":
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValueError("Название региона обязательно")
        region_id = str(payload.get("id") or "").strip() or _slugify(name)
        return cls(
            id=region_id,
            name=name,
            description=str(payload.get("description") or "").strip(),
        )


def _slugify(value: str) -> str:
    transliterated = value.lower().translate(
        str.maketrans(
            "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
            "abvgdeejzijklmnoprstufhccss_y_eua",
        )
    )
    cleaned = "".join(
        char if char.isalnum() else "-" for char in transliterated
    )
    return "-".join(part for part in cleaned.split("-") if part) or "region"


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on", "да"}


def _normalise_host(value: str) -> str:
    value = value.strip()
    if "://" in value:
        value = urlsplit(value).hostname or ""
    return value.rstrip("/").lower()


def _deduplicate(servers: Iterable[Server]) -> tuple[list[Server], int]:
    seen_ids: set[str] = set()
    seen_keys: set[tuple[str, str, str]] = set()
    output: list[Server] = []
    skipped = 0
    for server in servers:
        if server.id in seen_ids or server.dedupe_key in seen_keys:
            skipped += 1
            continue
        seen_ids.add(server.id)
        seen_keys.add(server.dedupe_key)
        output.append(server)
    return output, skipped


def _flatten_json_servers(
    payload: Any,
) -> tuple[list[Mapping[str, Any]], list[str]]:
    items: list[Mapping[str, Any]] = []
    errors: list[str] = []

    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)], [
            f"Строка {index}: ожидался объект"
            for index, item in enumerate(payload, start=1)
            if not isinstance(item, dict)
        ]

    if not isinstance(payload, dict):
        return [], ["JSON должен содержать список серверов, объект servers или regions"]

    regions = payload.get("regions")
    if regions is not None:
        if not isinstance(regions, list):
            errors.append("Поле regions должно быть списком")
        else:
            for region_index, region in enumerate(regions, start=1):
                if not isinstance(region, dict):
                    errors.append(f"Регион {region_index}: ожидался объект")
                    continue
                name = str(region.get("name") or region.get("id") or "").strip()
                region_servers = region.get("servers") or []
                if not isinstance(region_servers, list):
                    errors.append(f"Регион {name or region_index}: servers должен быть списком")
                    continue
                for server_index, item in enumerate(region_servers, start=1):
                    if not isinstance(item, dict):
                        errors.append(
                            f"Регион {name or region_index}, сервер {server_index}: ожидался объект"
                        )
                        continue
                    merged = dict(item)
                    if name and not str(merged.get("region") or "").strip():
                        merged["region"] = name
                    items.append(merged)

    flat = payload.get("servers")
    if isinstance(flat, list):
        for index, item in enumerate(flat, start=1):
            if isinstance(item, dict):
                items.append(item)
            else:
                errors.append(f"Сервер {index}: ожидался объект")
    elif flat is not None:
        errors.append("Поле servers должно быть списком")

    if regions is None and flat is None:
        items.append(payload)
    return items, errors


def parse_servers_payload(
    text: str, fmt: str = "auto"
) -> tuple[list[Server], list[str]]:
    fmt = fmt.lower()
    if fmt == "auto":
        stripped = text.lstrip("\ufeff \t\r\n")
        fmt = "json" if stripped.startswith(("[", "{")) else "csv"

    servers: list[Server] = []
    errors: list[str] = []
    if fmt == "json":
        try:
            payload = json.loads(text.lstrip("\ufeff"))
        except json.JSONDecodeError as exc:
            return [], [f"Некорректный JSON: {exc}"]
        raw_items, shape_errors = _flatten_json_servers(payload)
        errors.extend(shape_errors)
        for index, item in enumerate(raw_items, start=1):
            try:
                servers.append(Server.from_dict(item))
            except (ValueError, TypeError) as exc:
                errors.append(f"Строка {index}: {exc}")
    elif fmt == "csv":
        try:
            reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
            if not reader.fieldnames or "host" not in {
                name.strip().lower() for name in reader.fieldnames
            }:
                return [], ["CSV должен содержать заголовок host"]
            for index, row in enumerate(reader, start=2):
                clean_row = {
                    (key or "").strip().lower(): value for key, value in row.items()
                }
                try:
                    servers.append(Server.from_dict(clean_row))
                except (ValueError, TypeError) as exc:
                    errors.append(f"Строка {index}: {exc}")
        except (csv.Error, UnicodeError) as exc:
            return [], [f"Некорректный CSV: {exc}"]
    else:
        return [], [f"Неизвестный формат: {fmt}"]

    unique, duplicates = _deduplicate(servers)
    if duplicates:
        errors.append(f"Пропущено дубликатов: {duplicates}")
    return unique, errors


@dataclass(slots=True)
class ImportSummary:

    added: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] | None = None

    def __post_init__(self) -> None:
        if self.errors is None:
            self.errors = []


def merge_server_lists(
    existing: Sequence[Server], incoming: Sequence[Server]
) -> tuple[list[Server], ImportSummary]:
    result = list(existing)
    summary = ImportSummary()

    for candidate in incoming:
        id_index = next(
            (index for index, item in enumerate(result) if item.id == candidate.id),
            None,
        )
        key_index = next(
            (
                index
                for index, item in enumerate(result)
                if item.dedupe_key == candidate.dedupe_key
            ),
            None,
        )
        index = id_index if id_index is not None else key_index
        if index is not None:
            current = result[index]
            merged = replace(
                candidate,
                id=current.id,
                source=candidate.source or current.source,
            )
            collision = any(
                other_index != index
                and (
                    item.id == merged.id or item.dedupe_key == merged.dedupe_key
                )
                for other_index, item in enumerate(result)
            )
            if collision:
                summary.skipped += 1
                continue
            if merged == current:
                summary.skipped += 1
            else:
                result[index] = merged
                summary.updated += 1
            continue
        result.append(candidate)
        summary.added += 1
    return result, summary


@dataclass(slots=True)
class RefreshOutcome:

    servers: list[Server]
    added: int
    skipped: int
    sources_ok: list[str]
    errors: list[str]
    notes: list[str]
    last_refresh: str

    @property
    def summary(self) -> str:
        parts = [f"Добавлено: {self.added}", f"Пропущено: {self.skipped}"]
        if self.sources_ok:
            parts.append("Источники: " + ", ".join(self.sources_ok))
        if self.errors:
            parts.append(f"Ошибок: {len(self.errors)}")
        return "; ".join(parts)


def _merge_refresh_candidates(
    current: list[Server], candidates: Iterable[Server]
) -> tuple[list[Server], int, int]:
    by_id = {server.id for server in current}
    by_key = {server.dedupe_key for server in current}
    added = skipped = 0
    for candidate in candidates:
        if candidate.id in by_id or candidate.dedupe_key in by_key:
            skipped += 1
            continue
        current.append(candidate)
        by_id.add(candidate.id)
        by_key.add(candidate.dedupe_key)
        added += 1
    return current, added, skipped


def refresh_servers(
    base_servers: Sequence[Server],
    *,
    timeout: float = 12.0,
    appid: int = 730,
    include_cm: bool = True,
    include_sdr: bool = True,
) -> RefreshOutcome:
    servers = list(base_servers)
    errors: list[str] = []
    notes: list[str] = []
    sources_ok: list[str] = []
    added = skipped = 0
    session = requests.Session()
    session.headers.update({"User-Agent": STEAM_USER_AGENT, "Accept": "application/json"})

    if include_cm:
        try:
            response = session.get(
                "https://api.steampowered.com/ISteamDirectory/GetCMList/v1/",
                params={"cellid": 0, "maxcount": 100},
                timeout=(min(timeout, 10.0), timeout),
            )
            response.raise_for_status()
            payload = response.json()
            body = payload.get("response", {}) if isinstance(payload, dict) else {}
            if body.get("result") != 1:
                raise ValueError(body.get("message") or "GetCMList вернул ошибку")
            websockets = body.get("serverlist_websockets") or []
            candidates: list[Server] = []
            seen_hosts: set[str] = set()
            for endpoint in websockets:
                host = str(endpoint).rsplit(":", 1)[0].strip().lower()
                if not host or host in seen_hosts:
                    continue
                seen_hosts.add(host)
                try:
                    candidates.append(
                        Server.from_dict(
                            {
                                "host": host,
                                "region": "Служебные узлы Steam",
                                "description": (
                                    "Steam Connection Manager (CM), служебный узел, "
                                    "не CDN. Нет публичного HTTP-файла для замера."
                                ),
                                "test_url": "",
                                "protocol": "https",
                                "enabled": False,
                                "source": "Steam Directory API",
                            }
                        )
                    )
                except ValueError as exc:
                    errors.append(f"GetCMList: {exc}")
            servers, new_count, skipped_count = _merge_refresh_candidates(
                servers, candidates
            )
            added += new_count
            skipped += skipped_count
            sources_ok.append("Steam Directory API (CM)")
            notes.append(f"CM websocket-хостов получено: {len(seen_hosts)}")
        except Exception as exc:
            message = f"GetCMList: {type(exc).__name__}: {exc}"
            errors.append(message)
            LOGGER.warning(message)

    if include_sdr:
        try:
            response = session.get(
                "https://api.steampowered.com/ISteamApps/GetSDRConfig/v1/",
                params={"appid": appid},
                timeout=(min(timeout, 10.0), timeout),
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or not payload.get("success"):
                raise ValueError("GetSDRConfig вернул success=false")
            pops = payload.get("pops", {})
            if not isinstance(pops, dict):
                raise ValueError("GetSDRConfig: отсутствует объект pops")
            candidates = []
            seen_pop_hosts: set[str] = set()
            for pop_code, pop in sorted(pops.items()):
                if not isinstance(pop, dict):
                    continue
                relays = pop.get("relays") or []
                if not isinstance(relays, list) or not relays:
                    notes.append(
                        f"SDR POP {pop_code}: {pop.get('desc', '')} (без публичных relay)"
                    )
                    continue
                relay = relays[0] if isinstance(relays[0], dict) else {}
                relay_ip = str(relay.get("ipv4") or "").strip()
                if not relay_ip or relay_ip in seen_pop_hosts:
                    continue
                seen_pop_hosts.add(relay_ip)
                port_range = relay.get("port_range") or []
                port_text = (
                    f"UDP {port_range[0]}-{port_range[1]}"
                    if isinstance(port_range, list) and len(port_range) >= 2
                    else "UDP"
                )
                desc = str(pop.get("desc") or pop_code)
                try:
                    candidates.append(
                        Server.from_dict(
                            {
                                "host": relay_ip,
                                "region": desc,
                                "description": (
                                    f"Steam SDR relay ({port_text}), служебный узел, "
                                    "не CDN. Нет HTTP-файла для замера."
                                ),
                                "test_url": "",
                                "protocol": "udp",
                                "enabled": False,
                                "source": "Steam SDR API",
                            }
                        )
                    )
                except ValueError as exc:
                    errors.append(f"GetSDRConfig: {exc}")
            servers, new_count, skipped_count = _merge_refresh_candidates(
                servers, candidates
            )
            added += new_count
            skipped += skipped_count
            sources_ok.append("Steam SDR API")
            notes.append(
                f"SDR POP с публичными relay: {len({c.host for c in candidates})}"
            )
        except Exception as exc:
            message = f"GetSDRConfig: {type(exc).__name__}: {exc}"
            errors.append(message)
            LOGGER.warning(message)

    session.close()
    return RefreshOutcome(
        servers=servers,
        added=added,
        skipped=skipped,
        sources_ok=sources_ok,
        errors=errors,
        notes=notes,
        last_refresh=utc_now_iso(),
    )


def fetch_catalogue_url(
    url: str, timeout: float = 15.0
) -> tuple[list[Server], list[str]]:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return [], ["URL должен начинаться с http:// или https://"]
    try:
        response = requests.get(
            url,
            timeout=(min(timeout, 10.0), timeout),
            headers={"User-Agent": STEAM_USER_AGENT, "Accept": "application/json, text/csv, */*"},
        )
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        fmt = "auto"
        if "json" in content_type:
            fmt = "json"
        elif "csv" in content_type:
            fmt = "csv"
        elif parsed.path.lower().endswith(".csv"):
            fmt = "csv"
        return parse_servers_payload(response.text, fmt)
    except Exception as exc:
        return [], [f"{type(exc).__name__}: {exc}"]


_FALLBACK_SEEDS: tuple[dict[str, Any], ...] = (
    {
        "host": "cdn.cloudflare.steamstatic.com",
        "region": "Глобальные CDN",
        "description": "Steam static CDN (Cloudflare)",
        "test_url": "https://cdn.cloudflare.steamstatic.com/client/installer/SteamSetup.exe",
        "protocol": "https",
        "enabled": True,
        "source": "builtin",
    },
    {
        "host": "cdn.akamai.steamstatic.com",
        "region": "Глобальные CDN",
        "description": "Steam static CDN (Akamai)",
        "test_url": "https://cdn.akamai.steamstatic.com/client/installer/SteamSetup.exe",
        "protocol": "https",
        "enabled": True,
        "source": "builtin",
    },
    {
        "host": "steamcontent.com",
        "region": "Глобальные CDN",
        "description": "Steam content CDN; нужен собственный доступный test_url",
        "test_url": "",
        "protocol": "https",
        "enabled": False,
        "source": "builtin",
    },
)


class ServerStore:

    def __init__(
        self,
        path: Path | None = None,
        bundled_path: Path | None = None,
    ) -> None:
        self.path = Path(path or SERVERS_FILE)
        self.bundled_path = Path(bundled_path or DEFAULT_SERVERS_FILE)
        self.servers: list[Server] = []
        self.regions: list[SteamRegion] = []
        self.meta: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.bundled_path.exists() and self.bundled_path != self.path:
                    shutil.copy2(self.bundled_path, self.path)
                    LOGGER.info("Bundled server catalogue copied to %s", self.path)
            except OSError as exc:
                LOGGER.warning("Could not copy bundled catalogue: %s", exc)

        source_path = self.path if self.path.exists() else self.bundled_path
        payload: Any = None
        if source_path.exists():
            try:
                payload = json.loads(source_path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                LOGGER.error("Could not read %s: %s", source_path, exc)

        self.regions = []
        if payload is not None:
            try:
                if isinstance(payload, dict):
                    self.meta = {
                        key: value
                        for key, value in payload.items()
                        if key
                        not in {"servers", "regions", "schema_version", "updated_at"}
                    }
                    raw_regions = payload.get("regions")
                    if isinstance(raw_regions, list):
                        for index, item in enumerate(raw_regions, start=1):
                            if not isinstance(item, dict):
                                LOGGER.warning("Region row %d ignored: not an object", index)
                                continue
                            try:
                                self.regions.append(SteamRegion.from_dict(item))
                            except (ValueError, TypeError) as exc:
                                LOGGER.warning("Region row %d ignored: %s", index, exc)
                    raw_items, shape_errors = _flatten_json_servers(payload)
                    for message in shape_errors:
                        LOGGER.warning("%s", message)
                elif isinstance(payload, list):
                    raw_items = payload
                else:
                    raise ValueError("Ожидался список, объект servers или regions")
                parsed: list[Server] = []
                for index, item in enumerate(raw_items, start=1):
                    try:
                        if not isinstance(item, dict):
                            raise ValueError("ожидался объект")
                        server = Server.from_dict(item)
                        if not server.region:
                            server = replace(server, region="Глобальные CDN")
                        parsed.append(server)
                    except (ValueError, TypeError) as exc:
                        LOGGER.warning("Server row %d ignored: %s", index, exc)
                self.servers, duplicates = _deduplicate(parsed)
                if duplicates:
                    LOGGER.warning("Skipped %d duplicate server rows", duplicates)
            except (ValueError, TypeError) as exc:
                LOGGER.error("Invalid server catalogue: %s", exc)

        if not self.servers:
            LOGGER.warning("Server catalogue is empty; using minimal fallback seeds")
            for item in _FALLBACK_SEEDS:
                try:
                    self.servers.append(Server.from_dict(item))
                except ValueError:
                    continue
            self.servers, _ = _deduplicate(self.servers)
        self._ensure_regions()

    def _ensure_regions(self) -> None:
        known = {region.name for region in self.regions}
        for server in self.servers:
            name = server.region.strip() or "Глобальные CDN"
            if name in known:
                continue
            self.regions.append(
                SteamRegion(
                    id=_slugify(name),
                    name=name,
                    description="Пользовательский профиль региона загрузки.",
                )
            )
            known.add(name)
        if not self.regions:
            self.regions.append(
                SteamRegion(
                    id="global",
                    name="Глобальные CDN",
                    description="Глобальные CDN-хосты Steam.",
                )
            )

    def save(self) -> None:
        self._ensure_regions()
        grouped: dict[str, list[Server]] = {
            region.name: [] for region in self.regions
        }
        for server in self.servers:
            grouped.setdefault(server.region or "Глобальные CDN", []).append(server)
        region_payload = [
            {
                **region.to_dict(),
                "servers": [server.to_dict() for server in grouped.get(region.name, [])],
            }
            for region in self.regions
        ]
        payload = {
            "schema_version": 2,
            "updated_at": utc_now_iso(),
            "regions": region_payload,
            **self.meta,
        }
        atomic_write_text(
            self.path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        )
        LOGGER.info(
            "Saved %d servers in %d regions to %s",
            len(self.servers),
            len(self.regions),
            self.path,
        )

    def replace_all(self, servers: Sequence[Server]) -> ImportSummary:
        cleaned, skipped = _deduplicate(servers)
        for server in cleaned:
            server.validate()
        self.servers = cleaned
        self._ensure_regions()
        return ImportSummary(added=len(cleaned), skipped=skipped)

    def add(self, server: Server) -> None:
        server.validate()
        if server.id in {item.id for item in self.servers}:
            raise ValueError("Сервер с таким ID уже существует")
        if server.dedupe_key in {item.dedupe_key for item in self.servers}:
            raise ValueError("Сервер с таким host и test_url уже существует в регионе")
        self.servers.append(server)
        self._ensure_regions()

    def update(self, server: Server) -> None:
        server.validate()
        for index, current in enumerate(self.servers):
            if current.id == server.id:
                duplicate = any(
                    other.id != server.id and other.dedupe_key == server.dedupe_key
                    for other in self.servers
                )
                if duplicate:
                    raise ValueError("Другой сервер уже использует этот host и test_url")
                self.servers[index] = server
                self._ensure_regions()
                return
        raise KeyError(f"Сервер {server.id} не найден")

    def delete(self, server_id: str) -> None:
        before = len(self.servers)
        self.servers = [server for server in self.servers if server.id != server_id]
        if len(self.servers) == before:
            raise KeyError(f"Сервер {server_id} не найден")

    def region_names(self) -> list[str]:
        names: list[str] = []
        for region in self.regions:
            if region.name not in names:
                names.append(region.name)
        for server in self.servers:
            name = server.region or "Глобальные CDN"
            if name not in names:
                names.append(name)
        return names

    def region_by_name(self, name: str) -> SteamRegion | None:
        return next((region for region in self.regions if region.name == name), None)

    def servers_for_region(self, region: str) -> list[Server]:
        return [server for server in self.servers if server.region == region]

    def enabled_servers(self, region: str | None = None) -> list[Server]:
        return [
            server
            for server in self.servers
            if server.enabled and (region is None or server.region == region)
        ]

    def export_json(self, path: Path, servers: Sequence[Server] | None = None) -> None:
        payload = {
            "schema_version": 2,
            "exported_at": utc_now_iso(),
            "servers": [server.to_dict() for server in (servers or self.servers)],
        }
        atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")

    def export_csv(self, path: Path, servers: Sequence[Server] | None = None) -> None:
        temp_path = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        path.parent.mkdir(parents=True, exist_ok=True)
        with temp_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=SERVER_FIELDS)
            writer.writeheader()
            for server in servers or self.servers:
                row = server.to_dict()
                row["enabled"] = "true" if server.enabled else "false"
                writer.writerow(row)
        temp_path.replace(path)

    def import_file(self, path: Path) -> ImportSummary:
        text = path.read_text(encoding="utf-8-sig")
        fmt = "csv" if path.suffix.lower() == ".csv" else "json"
        incoming, errors = parse_servers_payload(text, fmt)
        merged, summary = merge_server_lists(self.servers, incoming)
        summary.errors = errors + list(summary.errors or [])
        self.servers = merged
        self.save()
        return summary

    def refresh_from_public_sources(
        self,
        *,
        timeout: float = 12.0,
        appid: int = 730,
        include_cm: bool = True,
        include_sdr: bool = True,
    ) -> RefreshOutcome:
        outcome = refresh_servers(
            self.servers,
            timeout=timeout,
            appid=appid,
            include_cm=include_cm,
            include_sdr=include_sdr,
        )
        self.servers = outcome.servers
        self._ensure_regions()
        self.meta["last_refresh"] = outcome.last_refresh
        self.meta["last_refresh_sources"] = outcome.sources_ok
        if outcome.added:
            self.save()
        return outcome
