from __future__ import annotations

import logging
import os
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import requests

from disk_utils import BYTES_IN_MB, DiskError, TempWorkspace, format_bytes
from servers import Server

LOGGER = logging.getLogger(__name__)

STATUS_WAITING = "Ожидание"
STATUS_TESTING = "Проверка…"
STATUS_DOWNLOADING = "Загрузка…"
STATUS_OK = "OK"
STATUS_NO_URL = "Нет тестового URL"
STATUS_ERROR = "Ошибка"
STATUS_CANCELLED = "Отменено"

DISK_RESERVE_BYTES = 64 * BYTES_IN_MB


class DownloadError(RuntimeError):

    def __init__(
        self,
        message: str,
        *,
        http_status: int | None = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.retryable = retryable


@dataclass(frozen=True, slots=True)
class TestSettings:

    duration_sec: float = 6.0
    repeats: int = 2
    connect_timeout: float = 8.0
    read_timeout: float = 15.0
    chunk_size: int = 256 * 1024
    write_to_disk: bool = True
    repeat_until_duration: bool = True
    retries: int = 2
    retry_backoff_sec: float = 1.0
    parallel: bool = False
    parallel_workers: int = 2
    min_free_mb: int = 512
    verify_ssl: bool = True
    download_region: str = ""

    @classmethod
    def from_app_settings(cls, values: dict[str, Any]) -> "TestSettings":
        chunk_kb = int(values.get("chunk_size_kb", 256))
        settings = cls(
            duration_sec=float(values.get("duration_sec", 6.0)),
            repeats=int(values.get("repeats", 2)),
            connect_timeout=float(values.get("connect_timeout", 8.0)),
            read_timeout=float(values.get("read_timeout", 15.0)),
            chunk_size=chunk_kb * 1024,
            write_to_disk=bool(values.get("write_to_disk", True)),
            repeat_until_duration=bool(values.get("repeat_until_duration", True)),
            retries=int(values.get("retries", 2)),
            retry_backoff_sec=float(values.get("retry_backoff_sec", 1.0)),
            parallel=bool(values.get("parallel", False)),
            parallel_workers=int(values.get("parallel_workers", 2)),
            min_free_mb=int(values.get("min_free_mb", 512)),
            verify_ssl=bool(values.get("verify_ssl", True)),
            download_region=str(values.get("download_region") or "").strip(),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if not 0.5 <= self.duration_sec <= 300:
            raise ValueError("Длительность замера должна быть от 0,5 до 300 секунд")
        if not 1 <= self.repeats <= 20:
            raise ValueError("Количество повторов должно быть от 1 до 20")
        if not 1 <= self.connect_timeout <= 120:
            raise ValueError("Таймаут подключения должен быть от 1 до 120 секунд")
        if not 1 <= self.read_timeout <= 300:
            raise ValueError("Таймаут чтения должен быть от 1 до 300 секунд")
        if not 4 * 1024 <= self.chunk_size <= 16 * 1024 * 1024:
            raise ValueError("Размер чанка должен быть от 4 КБ до 16 МБ")
        if not 0 <= self.retries <= 5:
            raise ValueError("Количество retry должно быть от 0 до 5")
        if not 1 <= self.parallel_workers <= 16:
            raise ValueError("Число параллельных потоков должно быть от 1 до 16")
        if self.min_free_mb < 64:
            raise ValueError("Минимальный запас свободного места — не менее 64 МБ")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["chunk_size_kb"] = self.chunk_size // 1024
        return data


@dataclass(slots=True)
class TestResult:

    server_id: str
    host: str
    region: str = ""
    description: str = ""
    test_url: str = ""
    status: str = STATUS_WAITING
    speed_mb_s: float = 0.0
    latency_ms: float | None = None
    bytes_downloaded: int = 0
    elapsed_sec: float = 0.0
    repeats_completed: int = 0
    repeats_requested: int = 1
    attempts: int = 0
    http_status: int | None = None
    effective_url: str = ""
    wrote_bytes: int = 0
    write_to_disk: bool = False
    error: str = ""
    started_at: str = ""
    finished_at: str = ""

    @classmethod
    def from_server(
        cls, server: Server, settings: TestSettings
    ) -> "TestResult":
        return cls(
            server_id=server.id,
            host=server.host,
            region=server.region,
            description=server.description,
            test_url=server.test_url,
            repeats_requested=settings.repeats,
            write_to_disk=settings.write_to_disk,
            status=STATUS_WAITING,
        )

    @property
    def is_successful(self) -> bool:
        return self.status == STATUS_OK and self.speed_mb_s > 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RepeatOutcome:

    speed_mb_s: float
    bytes_downloaded: int
    elapsed_sec: float
    latency_ms: float | None
    attempts: int
    http_status: int | None
    effective_url: str
    wrote_bytes: int


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class SpeedTestRunner:

    def __init__(
        self,
        servers: Sequence[Server],
        settings: TestSettings,
        target_path: Path,
        events: "queue.Queue[dict[str, Any]]",
    ) -> None:
        self.servers = list(servers)
        self.settings = settings
        self.target_path = Path(target_path)
        self.events = events
        self.results: list[TestResult] = []
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self._active_responses: set[requests.Response] = set()
        self._response_lock = threading.Lock()
        self._completed = 0

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.is_running:
            raise RuntimeError("Тест уже выполняется")
        if not self.servers:
            raise ValueError("Нет включённых серверов для тестирования")
        self._cancel.clear()
        self._completed = 0
        self.results = []
        self._thread = threading.Thread(
            target=self._run,
            name="steam-speed-test-runner",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._cancel.set()
        with self._response_lock:
            responses = list(self._active_responses)
        for response in responses:
            try:
                response.close()
            except Exception:
                LOGGER.debug("Error closing active response", exc_info=True)

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def _emit(self, event_type: str, **payload: Any) -> None:
        self.events.put({"type": event_type, **payload})

    def _log(self, message: str, level: str = "info") -> None:
        log_method = getattr(LOGGER, level, LOGGER.info)
        log_method(message)
        self._emit("log", message=message, level=level)

    def _run(self) -> None:
        workspace: TempWorkspace | None = None
        cancelled = False
        try:
            self._emit(
                "test_started",
                total=len(self.servers),
                target=str(self.target_path),
                write_to_disk=self.settings.write_to_disk,
            )
            self._log(
                f"Старт: {len(self.servers)} сервер(ов), "
                f"регион: {self.settings.download_region or 'не указан'}, "
                f"{self.settings.repeats} повтор(ов), "
                f"{self.settings.duration_sec:.1f} с на повтор; "
                f"запись на диск: {'вкл' if self.settings.write_to_disk else 'выкл'}"
            )
            if self.settings.write_to_disk:
                workspace = TempWorkspace(self.target_path)
                workspace.create()
                self._log(f"Временная папка: {workspace.path}")

            if self.settings.parallel:
                self._run_parallel(workspace)
            else:
                self._run_serial(workspace)
        except Exception as exc:
            LOGGER.exception("Fatal runner error")
            self._emit("runner_error", message=f"{type(exc).__name__}: {exc}")
            self._log(f"Критическая ошибка теста: {exc}", "error")
        finally:
            cancelled = self._cancel.is_set()
            if workspace is not None:
                workspace.cleanup()
            self._emit(
                "all_finished",
                cancelled=cancelled,
                completed=len(self.results),
                total=len(self.servers),
            )

    def _run_serial(self, workspace: TempWorkspace | None) -> None:
        for server in self.servers:
            if self._cancel.is_set():
                break
            result = self._test_server(server, workspace)
            self._completed += 1
            self.results.append(result)
            self._emit("server_finished", result=result.to_dict())

    def _run_parallel(self, workspace: TempWorkspace | None) -> None:
        workers = min(self.settings.parallel_workers, len(self.servers))
        self._log(f"Параллельный режим: {workers} поток(а/ов)")
        with ThreadPoolExecutor(
            max_workers=workers, thread_name_prefix="steam-speed-test"
        ) as executor:
            future_map = {
                executor.submit(self._test_server, server, workspace): server
                for server in self.servers
            }
            for future in as_completed(future_map):
                server = future_map[future]
                try:
                    result = future.result()
                except Exception as exc:
                    LOGGER.exception("Unhandled per-server error for %s", server.host)
                    result = TestResult.from_server(server, self.settings)
                    result.status = STATUS_ERROR
                    result.error = f"{type(exc).__name__}: {exc}"
                    result.finished_at = _utc_now()
                self._completed += 1
                self.results.append(result)
                self._emit("server_finished", result=result.to_dict())

    def _test_server(
        self, server: Server, workspace: TempWorkspace | None
    ) -> TestResult:
        result = TestResult.from_server(server, self.settings)
        result.started_at = _utc_now()
        self._emit("server_started", server_id=server.id, host=server.host)

        if not server.test_url:
            result.status = STATUS_NO_URL
            result.error = "У сервера не задан test_url"
            result.finished_at = _utc_now()
            self._log(f"{server.host}: нет тестового URL", "warning")
            return result

        if self._cancel.is_set():
            result.status = STATUS_CANCELLED
            result.finished_at = _utc_now()
            return result

        self._log(f"Тест {server.host} ({server.region or 'без региона'})")
        session = requests.Session()
        session.headers.update(
            {
                "User-Agent": "SteamDownloadSpeedTester/1.0 (speed benchmark)",
                "Accept": "*/*",
                "Accept-Encoding": "identity",
                "Connection": "keep-alive",
            }
        )

        best: RepeatOutcome | None = None
        last_error = ""
        last_http_status: int | None = None
        total_attempts = 0
        completed_repeats = 0
        latency_values: list[float] = []
        try:
            preflight_latency, preflight_status = self._preflight(session, server)
            if preflight_latency is not None:
                latency_values.append(preflight_latency)
            if preflight_status is not None:
                last_http_status = preflight_status

            for repeat_index in range(1, self.settings.repeats + 1):
                if self._cancel.is_set():
                    break
                self._emit(
                    "server_progress",
                    server_id=server.id,
                    status=STATUS_DOWNLOADING,
                    speed_mb_s=0.0,
                    bytes=0,
                    latency_ms=None,
                    repeat=repeat_index,
                )
                repeat, attempts, repeat_error = self._download_repeat_with_retries(
                    session, server, workspace, repeat_index
                )
                total_attempts += attempts
                if repeat is None:
                    last_error = repeat_error or "замер не завершён"
                    break
                completed_repeats += 1
                if repeat.latency_ms is not None:
                    latency_values.append(repeat.latency_ms)
                if repeat.http_status is not None:
                    last_http_status = repeat.http_status
                if best is None or repeat.speed_mb_s > best.speed_mb_s:
                    best = repeat

            if self._cancel.is_set() and best is None:
                result.status = STATUS_CANCELLED
                result.error = "Тест остановлен пользователем"
                result.attempts = total_attempts
            elif best is None:
                result.status = STATUS_ERROR
                result.error = last_error or "не удалось скачать данные"
                result.attempts = total_attempts
            else:
                result.status = STATUS_OK
                result.speed_mb_s = best.speed_mb_s
                result.bytes_downloaded = best.bytes_downloaded
                result.elapsed_sec = best.elapsed_sec
                result.wrote_bytes = best.wrote_bytes
                result.attempts = total_attempts
                result.repeats_completed = completed_repeats
                result.http_status = best.http_status or last_http_status
                result.effective_url = best.effective_url
                result.error = ""
                if self._cancel.is_set():
                    result.status = STATUS_CANCELLED
                    result.error = "Тест остановлен; показан лучший завершённый замер"
        except Exception as exc:
            LOGGER.exception("Server test failed: %s", server.host)
            if self._cancel.is_set():
                result.status = STATUS_CANCELLED
                result.error = "Тест остановлен пользователем"
            else:
                result.status = STATUS_ERROR
                result.error = f"{type(exc).__name__}: {exc}"
            result.attempts = total_attempts
        finally:
            session.close()
            result.latency_ms = min(latency_values) if latency_values else None
            result.http_status = result.http_status or last_http_status
            if result.attempts == 0:
                result.attempts = total_attempts
            result.finished_at = _utc_now()
            if result.status == STATUS_OK:
                self._log(
                    f"{server.host}: {result.speed_mb_s:.2f} МБ/с, "
                    f"{result.bytes_downloaded / BYTES_IN_MB:.1f} МБ, "
                    f"задержка {result.latency_ms or 0:.0f} мс"
                )
            elif result.status != STATUS_CANCELLED:
                self._log(
                    f"{server.host}: {result.status}. {result.error}", "warning"
                )
            else:
                self._log(f"{server.host}: тест отменён", "warning")
        return result

    def _preflight(
        self, session: requests.Session, server: Server
    ) -> tuple[float | None, int | None]:
        timeout = (self.settings.connect_timeout, min(self.settings.read_timeout, 15.0))
        head_latency: float | None = None
        head_status: int | None = None
        if self._cancel.is_set():
            return None, None
        try:
            started = time.perf_counter()
            response = session.head(
                server.test_url,
                timeout=timeout,
                allow_redirects=True,
                verify=self.settings.verify_ssl,
            )
            with self._response_lock:
                self._active_responses.add(response)
            try:
                head_latency = (time.perf_counter() - started) * 1000.0
                head_status = response.status_code
            finally:
                with self._response_lock:
                    self._active_responses.discard(response)
                response.close()
            if 200 <= head_status < 400:
                return head_latency, head_status
            LOGGER.debug("HEAD %s returned %s", server.host, head_status)
        except requests.RequestException as exc:
            LOGGER.debug("HEAD failed for %s: %s", server.host, exc)

        if self._cancel.is_set():
            return head_latency, head_status
        try:
            started = time.perf_counter()
            response = session.get(
                server.test_url,
                headers={"Range": "bytes=0-65535"},
                timeout=timeout,
                stream=True,
                allow_redirects=True,
                verify=self.settings.verify_ssl,
            )
            with self._response_lock:
                self._active_responses.add(response)
            try:
                range_latency = (time.perf_counter() - started) * 1000.0
                range_status = response.status_code
                next(response.iter_content(64 * 1024), b"")
            finally:
                with self._response_lock:
                    self._active_responses.discard(response)
                response.close()
            if head_latency is None or range_latency < head_latency:
                head_latency = range_latency
            head_status = range_status
        except (requests.RequestException, StopIteration) as exc:
            LOGGER.debug("Range preflight failed for %s: %s", server.host, exc)
        return head_latency, head_status

    def _download_repeat_with_retries(
        self,
        session: requests.Session,
        server: Server,
        workspace: TempWorkspace | None,
        repeat_index: int,
    ) -> tuple[RepeatOutcome | None, int, str]:
        attempts = 0
        last_error = ""
        for attempt_index in range(self.settings.retries + 1):
            if self._cancel.is_set():
                return None, attempts, "замер отменён"
            attempts += 1
            try:
                return (
                    self._download_repeat(
                        session, server, workspace, repeat_index, attempts
                    ),
                    attempts,
                    "",
                )
            except DiskError as exc:
                last_error = str(exc)
                self._log(f"{server.host}: ошибка диска: {last_error}", "error")
                return None, attempts, last_error
            except DownloadError as exc:
                last_error = str(exc)
                if not exc.retryable:
                    break
                if attempt_index >= self.settings.retries:
                    break
                delay = self.settings.retry_backoff_sec * (2**attempt_index)
                self._log(
                    f"{server.host}: попытка {attempts} не удалась ({last_error}); "
                    f"повтор через {delay:.1f} с",
                    "warning",
                )
                if self._cancel.wait(delay):
                    return None, attempts, "замер отменён"
            except requests.RequestException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt_index >= self.settings.retries:
                    break
                delay = self.settings.retry_backoff_sec * (2**attempt_index)
                self._log(
                    f"{server.host}: сеть ({last_error}); повтор через {delay:.1f} с",
                    "warning",
                )
                if self._cancel.wait(delay):
                    return None, attempts, "замер отменён"
            except OSError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                break
            except Exception:
                if self._cancel.is_set():
                    return None, attempts, "замер отменён"
                raise
        LOGGER.debug("Repeat %d failed for %s: %s", repeat_index, server.host, last_error)
        if last_error:
            self._emit(
                "server_progress",
                server_id=server.id,
                status=STATUS_ERROR,
                speed_mb_s=0.0,
                bytes=0,
                latency_ms=None,
                repeat=repeat_index,
                error=last_error,
            )
        return None, attempts, last_error

    def _download_repeat(
        self,
        session: requests.Session,
        server: Server,
        workspace: TempWorkspace | None,
        repeat_index: int,
        attempt_number: int,
    ) -> RepeatOutcome:
        if not server.test_url:
            raise DownloadError("нет тестового URL", retryable=False)

        temp_path: Path | None = None
        file_handle = None
        if workspace is not None:
            if workspace.free_bytes() < DISK_RESERVE_BYTES:
                raise DiskError(
                    f"На диске осталось менее {format_bytes(DISK_RESERVE_BYTES)}"
                )
            safe_id = "".join(
                ch if ch.isalnum() or ch in "-_" else "_" for ch in server.id
            )[:48]
            temp_path = workspace.file_path(
                f"download-{safe_id}-r{repeat_index}-a{attempt_number}.bin"
            )
            try:
                file_handle = temp_path.open("wb", buffering=1024 * 1024)
            except OSError as exc:
                raise DiskError(f"Не удалось открыть временный файл: {exc}") from exc

        started = time.perf_counter()
        total_bytes = 0
        wrote_bytes = 0
        last_progress = 0.0
        last_free_check = started
        last_http_status: int | None = None
        effective_url = ""
        latency_values: list[float] = []

        try:
            while not self._cancel.is_set():
                elapsed = time.perf_counter() - started
                if elapsed >= self.settings.duration_sec:
                    break
                if workspace is not None:
                    now = time.perf_counter()
                    if now - last_free_check >= 0.75:
                        last_free_check = now
                        if workspace.free_bytes() < DISK_RESERVE_BYTES:
                            raise DiskError(
                                "Свободное место на диске заканчивается; "
                                "тест остановлен для защиты данных"
                            )

                request_started = time.perf_counter()
                response = session.get(
                    server.test_url,
                    timeout=(
                        self.settings.connect_timeout,
                        self.settings.read_timeout,
                    ),
                    stream=True,
                    allow_redirects=True,
                    verify=self.settings.verify_ssl,
                )
                with self._response_lock:
                    self._active_responses.add(response)
                try:
                    header_latency = (time.perf_counter() - request_started) * 1000.0
                    latency_values.append(header_latency)
                    last_http_status = response.status_code
                    effective_url = response.url
                    if not 200 <= response.status_code < 300:
                        raise DownloadError(
                            f"HTTP {response.status_code}",
                            http_status=response.status_code,
                            retryable=True,
                        )
                    got_any = False
                    for chunk in response.iter_content(
                        chunk_size=self.settings.chunk_size
                    ):
                        if self._cancel.is_set():
                            break
                        if not chunk:
                            continue
                        got_any = True
                        total_bytes += len(chunk)
                        if file_handle is not None:
                            try:
                                file_handle.write(chunk)
                            except OSError as exc:
                                raise DiskError(
                                    f"Ошибка записи на диск: {exc}"
                                ) from exc
                            wrote_bytes += len(chunk)
                        now = time.perf_counter()
                        elapsed_now = now - started
                        if now - last_progress >= 0.2:
                            last_progress = now
                            speed = (
                                total_bytes / BYTES_IN_MB / elapsed_now
                                if elapsed_now > 0
                                else 0.0
                            )
                            self._emit(
                                "server_progress",
                                server_id=server.id,
                                status=STATUS_DOWNLOADING,
                                speed_mb_s=speed,
                                bytes=total_bytes,
                                latency_ms=min(latency_values),
                                repeat=repeat_index,
                            )
                        if elapsed_now >= self.settings.duration_sec:
                            break
                    if self._cancel.is_set():
                        break
                    if not got_any:
                        raise DownloadError(
                            f"пустой ответ (HTTP {response.status_code})",
                            http_status=response.status_code,
                            retryable=True,
                        )
                    if time.perf_counter() - started >= self.settings.duration_sec:
                        break
                    if not self.settings.repeat_until_duration:
                        break
                finally:
                    with self._response_lock:
                        self._active_responses.discard(response)
                    response.close()

            if file_handle is not None:
                try:
                    file_handle.flush()
                    if not self._cancel.is_set():
                        os.fsync(file_handle.fileno())
                except OSError as exc:
                    raise DiskError(f"Не удалось сбросить данные на диск: {exc}") from exc

            elapsed = time.perf_counter() - started
            if self._cancel.is_set():
                raise DownloadError("замер отменён", retryable=False)
            if total_bytes <= 0 or elapsed <= 0:
                raise DownloadError("получено 0 байт", retryable=True)
            speed_mb_s = total_bytes / BYTES_IN_MB / elapsed
            return RepeatOutcome(
                speed_mb_s=speed_mb_s,
                bytes_downloaded=total_bytes,
                elapsed_sec=elapsed,
                latency_ms=min(latency_values) if latency_values else None,
                attempts=1,
                http_status=last_http_status,
                effective_url=effective_url,
                wrote_bytes=wrote_bytes,
            )
        finally:
            if file_handle is not None:
                try:
                    file_handle.close()
                except OSError:
                    LOGGER.debug("Could not close temp file %s", temp_path)
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    LOGGER.warning("Could not delete temp file %s", temp_path)


def build_waiting_results(
    servers: Iterable[Server], settings: TestSettings
) -> dict[str, TestResult]:
    return {server.id: TestResult.from_server(server, settings) for server in servers}


def serialize_results(
    results: Sequence[TestResult],
    settings: TestSettings,
    target: str,
    best_server_id: str | None = None,
) -> dict[str, Any]:
    best = next(
        (result for result in results if result.server_id == best_server_id), None
    )
    return {
        "schema_version": 1,
        "generated_at": _utc_now(),
        "settings": {
            **settings.to_dict(),
            "target_path": target,
        },
        "best_server": best.to_dict() if best else None,
        "results": [result.to_dict() for result in results],
    }
