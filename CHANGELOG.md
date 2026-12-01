# Журнал изменений

Все заметные изменения проекта фиксируются в этом файле.

Формат записи:

- **Добавлено** — новые возможности.
- **Изменено** — изменения существующего поведения.
- **Исправлено** — исправления ошибок.
- **Удалено** — то, что больше не поддерживается.

---

## 1.1 — 01.12.2026

Multilingual release.

### Added

- Interface languages: English, Russian, Spanish, German and French.
- Small language selector in the top-left corner of the window with a compact
  dropdown and the current code (`EN`, `RU`, `ES`, `DE`, `FR`).
- `--lang` / `--language` command-line option (`en`, `ru`, `es`, `de`, `fr`).
- `i18n.py` module with translations, localized region names and byte units.
- The selected language is persisted in settings.

## 1.0 — 30.11.2026

First public release.

### Added

- One-button testing of all Steam download regions.
- Catalogue of 32 region profiles and 160 enabled CDN servers.
- Real test downloads written to the selected disk.
- Automatic selection of the best CDN within each region.
- Recommendation of the best region and the best CDN.
- Region ranking by speed with ping and CDN name.
- Speed displayed in Mbit/s.
- Total throughput during the test and peak aggregate throughput.
- Button to copy the recommended region.
- Free-space and real-write validation before start.
- Automatic cleanup of temporary files after a test, cancellation and close.
- Stop button with graceful thread shutdown.
- Retries and timeouts for unstable connections.
- Rotating logs for diagnostics.
- Dark Steam-inspired styling, spacious layout and application icon.
- Ready-made Windows exe and build script.

### Changed

- The interface was simplified to “choose a disk → one button → result”.
- Removed the server editor, export, log panel, manual region selection and
  extra parameters.
- Removed the version from the window title.

### Fixed

- Aggregate speed of parallel measurements is no longer lost: a dedicated
  throughput and peak indicator was added.

