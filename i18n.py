from __future__ import annotations

from typing import Any

DEFAULT_LANGUAGE = "en"
LANGUAGE_CODES = ("en", "ru", "es", "de", "fr")
LANGUAGE_LABELS = {
    "en": "English",
    "ru": "Русский",
    "es": "Español",
    "de": "Deutsch",
    "fr": "Français",
}

_current = DEFAULT_LANGUAGE


def normalize_language(code: str | None) -> str:
    value = (code or "").strip().lower().replace("_", "-").split("-", 1)[0]
    return value if value in LANGUAGE_CODES else DEFAULT_LANGUAGE


def set_language(code: str | None) -> str:
    global _current
    _current = normalize_language(code)
    return _current


def get_language() -> str:
    return _current


def language_label(code: str | None = None) -> str:
    return LANGUAGE_LABELS.get(normalize_language(code or _current), "English")


def _format(text: str, values: dict[str, Any]) -> str:
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError):
        return text


def t(key: str, **values: Any) -> str:
    entry = TRANSLATIONS.get(key)
    if not entry:
        return key
    text = entry.get(_current) or entry.get(DEFAULT_LANGUAGE) or key
    return _format(text, values)


TRANSLATIONS: dict[str, dict[str, str]] = {
    "app.subtitle": {
        "en": "CHECK ALL STEAM DOWNLOAD REGIONS",
        "ru": "ПРОВЕРКА ВСЕХ РЕГИОНОВ ЗАГРУЗКИ STEAM",
        "es": "COMPRUEBA TODAS LAS REGIONES DE DESCARGA DE STEAM",
        "de": "ALLE STEAM-DOWNLOAD-REGIONEN PRÜFEN",
        "fr": "VÉRIFIER TOUTES LES RÉGIONS DE TÉLÉCHARGEMENT STEAM",
    },
    "header.stats": {
        "en": "{regions} regions  •  {servers} CDN servers",
        "ru": "{regions} регионов  •  {servers} CDN-серверов",
        "es": "{regions} regiones  •  {servers} servidores CDN",
        "de": "{regions} Regionen  •  {servers} CDN-Server",
        "fr": "{regions} régions  •  {servers} serveurs CDN",
    },
    "disk.section": {
        "en": "1 · Test disk",
        "ru": "1 · Диск для проверки",
        "es": "1 · Disco de prueba",
        "de": "1 · Testlaufwerk",
        "fr": "1 · Disque de test",
    },
    "disk.subtitle": {
        "en": "Where to temporarily download test data",
        "ru": "Куда временно скачивать тестовые данные",
        "es": "Dónde descargar temporalmente los datos de prueba",
        "de": "Wohin Testdaten vorübergehend geladen werden",
        "fr": "Où télécharger temporairement les données de test",
    },
    "disk.browse": {
        "en": "Browse…",
        "ru": "Обзор…",
        "es": "Examinar…",
        "de": "Durchsuchen…",
        "fr": "Parcourir…",
    },
    "disk.refresh": {
        "en": "Refresh",
        "ru": "Обновить",
        "es": "Actualizar",
        "de": "Aktualisieren",
        "fr": "Actualiser",
    },
    "disk.safety1": {
        "en": "✓  Free space and real write test before start",
        "ru": "✓  Проверка свободного места и реальной записи перед стартом",
        "es": "✓  Comprobación de espacio libre y escritura real antes de empezar",
        "de": "✓  Prüfung von freiem Speicher und echtem Schreiben vor dem Start",
        "fr": "✓  Vérification de l'espace libre et de l'écriture réelle avant le démarrage",
    },
    "disk.safety2": {
        "en": "✓  All temporary files are deleted after the test",
        "ru": "✓  Все временные файлы удаляются после проверки",
        "es": "✓  Todos los archivos temporales se eliminan después de la prueba",
        "de": "✓  Alle temporären Dateien werden nach dem Test gelöscht",
        "fr": "✓  Tous les fichiers temporaires sont supprimés après le test",
    },
    "disk.free": {
        "en": "{free} free",
        "ru": "{free} свободно",
        "es": "{free} libres",
        "de": "{free} frei",
        "fr": "{free} libres",
    },
    "disk.detail": {
        "en": "of {total} • write permissions are checked before start",
        "ru": "из {total} • права на запись проверяются перед стартом",
        "es": "de {total} • los permisos de escritura se comprueban antes de empezar",
        "de": "von {total} • Schreibrechte werden vor dem Start geprüft",
        "fr": "sur {total} • les droits d'écriture sont vérifiés avant le démarrage",
    },
    "disk.unavailable": {
        "en": "Disk unavailable",
        "ru": "Диск недоступен",
        "es": "Disco no disponible",
        "de": "Laufwerk nicht verfügbar",
        "fr": "Disque indisponible",
    },
    "disk.list_error": {
        "en": "Could not get the disk list: {error}",
        "ru": "Не удалось получить список дисков: {error}",
        "es": "No se pudo obtener la lista de discos: {error}",
        "de": "Laufwerksliste konnte nicht abgerufen werden: {error}",
        "fr": "Impossible d'obtenir la liste des disques : {error}",
    },
    "disk.folder_free": {
        "en": "📁 {path}  •  {free} free",
        "ru": "📁 {path}  •  свободно {free}",
        "es": "📁 {path}  •  {free} libres",
        "de": "📁 {path}  •  {free} frei",
        "fr": "📁 {path}  •  {free} libres",
    },
    "disk.label": {
        "en": "{prefix}{name}  •  {free} free of {total}",
        "ru": "{prefix}{name}  •  свободно {free} из {total}",
        "es": "{prefix}{name}  •  {free} libres de {total}",
        "de": "{prefix}{name}  •  {free} frei von {total}",
        "fr": "{prefix}{name}  •  {free} libres sur {total}",
    },
    "dialog.choose_folder": {
        "en": "Choose a disk or folder for temporary test data",
        "ru": "Выберите диск или папку для временных тестовых данных",
        "es": "Elige un disco o carpeta para los datos de prueba temporales",
        "de": "Wähle ein Laufwerk oder einen Ordner für temporäre Testdaten",
        "fr": "Choisissez un disque ou un dossier pour les données de test temporaires",
    },
    "disk.free_error": {
        "en": "Could not determine free space for {path}: {error}",
        "ru": "Не удалось определить свободное место для {path}: {error}",
        "es": "No se pudo determinar el espacio libre de {path}: {error}",
        "de": "Freier Speicher für {path} konnte nicht ermittelt werden: {error}",
        "fr": "Impossible de déterminer l'espace libre pour {path} : {error}",
    },
    "disk.invalid_path": {
        "en": "Invalid path: {path}",
        "ru": "Некорректный путь: {path}",
        "es": "Ruta no válida: {path}",
        "de": "Ungültiger Pfad: {path}",
        "fr": "Chemin non valide : {path}",
    },
    "disk.not_exist": {
        "en": "Folder does not exist: {target}",
        "ru": "Папка не существует: {target}",
        "es": "La carpeta no existe: {target}",
        "de": "Ordner existiert nicht: {target}",
        "fr": "Le dossier n'existe pas : {target}",
    },
    "disk.not_dir": {
        "en": "The selected path is not a folder: {target}",
        "ru": "Выбранный путь не является папкой: {target}",
        "es": "La ruta seleccionada no es una carpeta: {target}",
        "de": "Der ausgewählte Pfad ist kein Ordner: {target}",
        "fr": "Le chemin sélectionné n'est pas un dossier : {target}",
    },
    "disk.no_write": {
        "en": "No write permission for {target}. Choose another folder.\n{error}",
        "ru": "Нет прав на запись в {target}. Выберите другую папку.\n{error}",
        "es": "No hay permisos de escritura en {target}. Elige otra carpeta.\n{error}",
        "de": "Keine Schreibrechte für {target}. Wähle einen anderen Ordner.\n{error}",
        "fr": "Aucun droit d'écriture pour {target}. Choisissez un autre dossier.\n{error}",
    },
    "disk.not_enough": {
        "en": "Not enough free space: {free} available, at least {required} required. Choose another disk.",
        "ru": "Недостаточно свободного места: доступно {free}, требуется минимум {required}. Выберите другой диск.",
        "es": "No hay suficiente espacio libre: {free} disponibles, se requiere al menos {required}. Elige otro disco.",
        "de": "Nicht genügend freier Speicher: {free} verfügbar, mindestens {required} erforderlich. Wähle ein anderes Laufwerk.",
        "fr": "Espace libre insuffisant : {free} disponibles, au moins {required} requis. Choisissez un autre disque.",
    },
    "disk.temp_create": {
        "en": "Could not create a temporary folder in {target}: {error}",
        "ru": "Не удалось создать временную папку в {target}: {error}",
        "es": "No se pudo crear una carpeta temporal en {target}: {error}",
        "de": "Temporärer Ordner konnte nicht in {target} erstellt werden: {error}",
        "fr": "Impossible de créer un dossier temporaire dans {target} : {error}",
    },
    "disk.temp_not_created": {
        "en": "The temporary folder has not been created yet",
        "ru": "Временная папка ещё не создана",
        "es": "La carpeta temporal aún no se ha creado",
        "de": "Der temporäre Ordner wurde noch nicht erstellt",
        "fr": "Le dossier temporaire n'a pas encore été créé",
    },
    "disk.temp_empty_name": {
        "en": "Empty temporary file name",
        "ru": "Пустое имя временного файла",
        "es": "Nombre de archivo temporal vacío",
        "de": "Leerer Name für temporäre Datei",
        "fr": "Nom de fichier temporaire vide",
    },
    "test.section": {
        "en": "2 · Test",
        "ru": "2 · Проверка",
        "es": "2 · Prueba",
        "de": "2 · Test",
        "fr": "2 · Test",
    },
    "test.subtitle": {
        "en": "One button checks all Steam download regions and all available CDN servers.",
        "ru": "Одна кнопка проверяет все регионы загрузки Steam и все доступные CDN-серверы.",
        "es": "Un botón comprueba todas las regiones de descarga de Steam y todos los servidores CDN disponibles.",
        "de": "Eine Schaltfläche prüft alle Steam-Download-Regionen und alle verfügbaren CDN-Server.",
        "fr": "Un bouton vérifie toutes les régions de téléchargement Steam et tous les serveurs CDN disponibles.",
    },
    "test.start": {
        "en": "▶  CHECK ALL REGIONS",
        "ru": "▶  ПРОВЕРИТЬ ВСЕ РЕГИОНЫ",
        "es": "▶  COMPROBAR TODAS LAS REGIONES",
        "de": "▶  ALLE REGIONEN PRÜFEN",
        "fr": "▶  VÉRIFIER TOUTES LES RÉGIONS",
    },
    "test.starting": {
        "en": "⏳  CHECKING…",
        "ru": "⏳  ИДЁТ ПРОВЕРКА…",
        "es": "⏳  COMPROBANDO…",
        "de": "⏳  PRÜFUNG LÄUFT…",
        "fr": "⏳  VÉRIFICATION…",
    },
    "test.stop": {
        "en": "Stop",
        "ru": "Остановить",
        "es": "Detener",
        "de": "Stoppen",
        "fr": "Arrêter",
    },
    "test.ready": {
        "en": "Ready to test",
        "ru": "Готов к проверке",
        "es": "Listo para probar",
        "de": "Bereit zum Testen",
        "fr": "Prêt à tester",
    },
    "test.aggregate_idle": {
        "en": "Total throughput: —",
        "ru": "Суммарный поток: —",
        "es": "Rendimiento total: —",
        "de": "Gesamtdurchsatz: —",
        "fr": "Débit total : —",
    },
    "test.aggregate_zero": {
        "en": "Total throughput: 0 Mbit/s",
        "ru": "Суммарный поток: 0 Мбит/с",
        "es": "Rendimiento total: 0 Mbit/s",
        "de": "Gesamtdurchsatz: 0 Mbit/s",
        "fr": "Débit total : 0 Mbit/s",
    },
    "test.aggregate_live": {
        "en": "Total throughput: {value} Mbit/s  •  peak {peak} Mbit/s",
        "ru": "Суммарный поток: {value} Мбит/с  •  пик {peak} Мбит/с",
        "es": "Rendimiento total: {value} Mbit/s  •  pico {peak} Mbit/s",
        "de": "Gesamtdurchsatz: {value} Mbit/s  •  Spitze {peak} Mbit/s",
        "fr": "Débit total : {value} Mbit/s  •  pic {peak} Mbit/s",
    },
    "test.aggregate_peak": {
        "en": "Peak total throughput: {value} Mbit/s",
        "ru": "Пиковая суммарная скорость: {value} Мбит/с",
        "es": "Rendimiento total máximo: {value} Mbit/s",
        "de": "Spitzendurchsatz gesamt: {value} Mbit/s",
        "fr": "Débit total maximal : {value} Mbit/s",
    },
    "test.status_starting": {
        "en": "Starting test…",
        "ru": "Запуск проверки…",
        "es": "Iniciando la prueba…",
        "de": "Test wird gestartet…",
        "fr": "Démarrage du test…",
    },
    "test.preparing": {
        "en": "Preparing a temporary folder and checking the disk…",
        "ru": "Подготовка временной папки и проверка диска…",
        "es": "Preparando una carpeta temporal y comprobando el disco…",
        "de": "Temporärer Ordner wird vorbereitet und Laufwerk geprüft…",
        "fr": "Préparation d'un dossier temporaire et vérification du disque…",
    },
    "test.testing_zero": {
        "en": "Testing 0 of {total} CDN…",
        "ru": "Проверяю 0 из {total} CDN…",
        "es": "Probando 0 de {total} CDN…",
        "de": "Teste 0 von {total} CDN…",
        "fr": "Test de 0 sur {total} CDN…",
    },
    "test.testing": {
        "en": "Testing {done} of {total} CDN…",
        "ru": "Проверяю {done} из {total} CDN…",
        "es": "Probando {done} de {total} CDN…",
        "de": "Teste {done} von {total} CDN…",
        "fr": "Test de {done} sur {total} CDN…",
    },
    "test.region": {
        "en": "Region “{region}”  •  {host}",
        "ru": "Регион «{region}»  •  {host}",
        "es": "Región «{region}»  •  {host}",
        "de": "Region „{region}“  •  {host}",
        "fr": "Région « {region} »  •  {host}",
    },
    "test.region_speed": {
        "en": "Region “{region}”  •  {host}  •  {speed} Mbit/s",
        "ru": "Регион «{region}»  •  {host}  •  {speed} Мбит/с",
        "es": "Región «{region}»  •  {host}  •  {speed} Mbit/s",
        "de": "Region „{region}“  •  {host}  •  {speed} Mbit/s",
        "fr": "Région « {region} »  •  {host}  •  {speed} Mbit/s",
    },
    "test.stopping": {
        "en": "Stopping the test…",
        "ru": "Останавливаю проверку…",
        "es": "Deteniendo la prueba…",
        "de": "Test wird gestoppt…",
        "fr": "Arrêt du test…",
    },
    "test.stopping_detail": {
        "en": "Finishing current downloads and deleting temporary files…",
        "ru": "Завершаю текущие загрузки и удаляю временные файлы…",
        "es": "Finalizando las descargas actuales y eliminando los archivos temporales…",
        "de": "Aktuelle Downloads werden beendet und temporäre Dateien gelöscht…",
        "fr": "Fin des téléchargements en cours et suppression des fichiers temporaires…",
    },
    "test.status_error": {
        "en": "Test error",
        "ru": "Ошибка проверки",
        "es": "Error de la prueba",
        "de": "Testfehler",
        "fr": "Erreur du test",
    },
    "test.unknown_error": {
        "en": "unknown error",
        "ru": "неизвестная ошибка",
        "es": "error desconocido",
        "de": "unbekannter Fehler",
        "fr": "erreur inconnue",
    },
    "test.eta_min": {
        "en": "About {minutes} min {seconds} s left",
        "ru": "Осталось примерно {minutes} мин {seconds} с",
        "es": "Quedan unos {minutes} min {seconds} s",
        "de": "Noch etwa {minutes} Min. {seconds} Sek.",
        "fr": "Environ {minutes} min {seconds} s restantes",
    },
    "test.eta_sec": {
        "en": "About {seconds} s left",
        "ru": "Осталось примерно {seconds} с",
        "es": "Quedan unos {seconds} s",
        "de": "Noch etwa {seconds} Sek.",
        "fr": "Environ {seconds} s restantes",
    },
    "test.cancelled": {
        "en": "Test stopped: {done} of {total} CDN completed",
        "ru": "Проверка остановлена: завершено {done} из {total} CDN",
        "es": "Prueba detenida: {done} de {total} CDN completados",
        "de": "Test gestoppt: {done} von {total} CDN abgeschlossen",
        "fr": "Test arrêté : {done} sur {total} CDN terminés",
    },
    "test.cancelled_hint": {
        "en": "Showing results for completed servers.",
        "ru": "Показаны результаты по завершённым серверам.",
        "es": "Mostrando resultados de los servidores completados.",
        "de": "Ergebnisse der abgeschlossenen Server werden angezeigt.",
        "fr": "Affichage des résultats des serveurs terminés.",
    },
    "test.partial": {
        "en": "Test completed partially: {done} of {total} CDN",
        "ru": "Проверка завершена частично: {done} из {total} CDN",
        "es": "Prueba completada parcialmente: {done} de {total} CDN",
        "de": "Test teilweise abgeschlossen: {done} von {total} CDN",
        "fr": "Test partiellement terminé : {done} sur {total} CDN",
    },
    "test.done": {
        "en": "Done: {done} of {total} CDN tested",
        "ru": "Готово: проверено {done} из {total} CDN",
        "es": "Listo: {done} de {total} CDN probados",
        "de": "Fertig: {done} von {total} CDN getestet",
        "fr": "Terminé : {done} sur {total} CDN testés",
    },
    "test.done_hint": {
        "en": "Temporary files deleted.",
        "ru": "Временные файлы удалены.",
        "es": "Archivos temporales eliminados.",
        "de": "Temporäre Dateien gelöscht.",
        "fr": "Fichiers temporaires supprimés.",
    },
    "test.no_servers_title": {
        "en": "No servers",
        "ru": "Нет серверов",
        "es": "No hay servidores",
        "de": "Keine Server",
        "fr": "Aucun serveur",
    },
    "test.no_servers_text": {
        "en": "The catalogue has no enabled CDN servers. Reinstall the application.",
        "ru": "В каталоге нет включённых CDN-серверов. Переустановите приложение.",
        "es": "El catálogo no tiene servidores CDN habilitados. Reinstala la aplicación.",
        "de": "Der Katalog enthält keine aktivierten CDN-Server. Installiere die Anwendung neu.",
        "fr": "Le catalogue ne contient aucun serveur CDN activé. Réinstallez l'application.",
    },
    "test.disk_unavailable_title": {
        "en": "Disk unavailable",
        "ru": "Диск недоступен",
        "es": "Disco no disponible",
        "de": "Laufwerk nicht verfügbar",
        "fr": "Disque indisponible",
    },
    "test.disk_unavailable_text": {
        "en": "{error}\n\nChoose another disk or free up space.",
        "ru": "{error}\n\nВыберите другой диск или освободите место.",
        "es": "{error}\n\nElige otro disco o libera espacio.",
        "de": "{error}\n\nWähle ein anderes Laufwerk oder gib Speicher frei.",
        "fr": "{error}\n\nChoisissez un autre disque ou libérez de l'espace.",
    },
    "test.start_error_title": {
        "en": "Start error",
        "ru": "Ошибка запуска",
        "es": "Error de inicio",
        "de": "Startfehler",
        "fr": "Erreur de démarrage",
    },
    "test.clipboard_title": {
        "en": "Clipboard",
        "ru": "Буфер обмена",
        "es": "Portapapeles",
        "de": "Zwischenablage",
        "fr": "Presse-papiers",
    },
    "test.region_copied": {
        "en": "Region copied: {region}",
        "ru": "Регион скопирован: {region}",
        "es": "Región copiada: {region}",
        "de": "Region kopiert: {region}",
        "fr": "Région copiée : {region}",
    },
    "test.all_regions": {
        "en": "All Steam regions",
        "ru": "Все регионы Steam",
        "es": "Todas las regiones de Steam",
        "de": "Alle Steam-Regionen",
        "fr": "Toutes les régions Steam",
    },
    "results.section": {
        "en": "3 · Recommendation",
        "ru": "3 · Рекомендация",
        "es": "3 · Recomendación",
        "de": "3 · Empfehlung",
        "fr": "3 · Recommandation",
    },
    "results.subtitle": {
        "en": "best region and CDN from the test results",
        "ru": "лучший регион и CDN по результатам проверки",
        "es": "mejor región y CDN según los resultados",
        "de": "beste Region und bestes CDN laut Testergebnis",
        "fr": "meilleure région et meilleur CDN selon les résultats",
    },
    "results.not_started": {
        "en": "No test has been run yet",
        "ru": "Проверка ещё не запускалась",
        "es": "Todavía no se ha realizado ninguna prueba",
        "de": "Es wurde noch kein Test durchgeführt",
        "fr": "Aucun test n'a encore été lancé",
    },
    "results.hint": {
        "en": "Click “Check all regions” to get a recommendation.",
        "ru": "Нажмите «Проверить все регионы», чтобы получить рекомендацию.",
        "es": "Haz clic en «Comprobar todas las regiones» para obtener una recomendación.",
        "de": "Klicke auf „Alle Regionen prüfen“, um eine Empfehlung zu erhalten.",
        "fr": "Cliquez sur « Vérifier toutes les régions » pour obtenir une recommandation.",
    },
    "results.planned": {
        "en": "{regions} regions and {servers} CDN servers will be tested.",
        "ru": "Будет проверено {regions} региона и {servers} CDN-серверов.",
        "es": "Se probarán {regions} regiones y {servers} servidores CDN.",
        "de": "{regions} Regionen und {servers} CDN-Server werden getestet.",
        "fr": "{regions} régions et {servers} serveurs CDN seront testés.",
    },
    "results.copy": {
        "en": "Copy region",
        "ru": "Копировать регион",
        "es": "Copiar región",
        "de": "Region kopieren",
        "fr": "Copier la région",
    },
    "results.footer": {
        "en": "Speed is shown in Mbit/s. The test uses one stream per CDN, while Steam downloads with multiple streams, so the client's total speed may be higher. Steam selects the nearest CDN via DNS/Anycast; the region is set manually in Steam.",
        "ru": "Скорость указана в Мбит/с. Замер идёт одним потоком на CDN, а Steam качает в несколько потоков, поэтому суммарная скорость клиента может быть выше. Steam сам выбирает ближайший CDN через DNS/Anycast; регион выставляется в Steam вручную.",
        "es": "La velocidad se muestra en Mbit/s. La prueba usa un flujo por CDN, mientras que Steam descarga con varios flujos, por lo que la velocidad total del cliente puede ser mayor. Steam elige el CDN más cercano mediante DNS/Anycast; la región se ajusta manualmente en Steam.",
        "de": "Die Geschwindigkeit wird in Mbit/s angezeigt. Der Test verwendet einen Stream pro CDN, während Steam mit mehreren Streams herunterlädt, daher kann die Gesamtgeschwindigkeit des Clients höher sein. Steam wählt das nächste CDN per DNS/Anycast; die Region wird in Steam manuell eingestellt.",
        "fr": "La vitesse est affichée en Mbit/s. Le test utilise un flux par CDN, tandis que Steam télécharge avec plusieurs flux ; la vitesse totale du client peut donc être plus élevée. Steam choisit le CDN le plus proche via DNS/Anycast ; la région se règle manuellement dans Steam.",
    },
    "results.testing": {
        "en": "Testing…",
        "ru": "Идёт проверка…",
        "es": "Probando…",
        "de": "Test läuft…",
        "fr": "Test en cours…",
    },
    "results.testing_hint": {
        "en": "All Steam download regions are being tested. This may take 30–60 seconds.",
        "ru": "Проверяются все регионы загрузки Steam. Это может занять 30–60 секунд.",
        "es": "Se están probando todas las regiones de descarga de Steam. Puede tardar de 30 a 60 segundos.",
        "de": "Alle Steam-Download-Regionen werden getestet. Dies kann 30–60 Sekunden dauern.",
        "fr": "Toutes les régions de téléchargement Steam sont testées. Cela peut prendre 30 à 60 secondes.",
    },
    "results.after": {
        "en": "The recommendation will appear when the test finishes.",
        "ru": "Рекомендация появится после завершения.",
        "es": "La recomendación aparecerá cuando finalice la prueba.",
        "de": "Die Empfehlung erscheint nach Abschluss des Tests.",
        "fr": "La recommandation apparaîtra à la fin du test.",
    },
    "results.no_success": {
        "en": "No successful measurements",
        "ru": "Нет успешных замеров",
        "es": "No hay mediciones exitosas",
        "de": "Keine erfolgreichen Messungen",
        "fr": "Aucune mesure réussie",
    },
    "results.check_connection": {
        "en": "Check your internet connection and run the test again.",
        "ru": "Проверьте подключение к интернету и повторите проверку.",
        "es": "Comprueba tu conexión a internet y vuelve a realizar la prueba.",
        "de": "Prüfe deine Internetverbindung und starte den Test erneut.",
        "fr": "Vérifiez votre connexion Internet et relancez le test.",
    },
    "results.no_data": {
        "en": "No CDN returned data. Your network or ISP may be blocking the download.",
        "ru": "Ни один CDN не отдал данные. Возможно, сеть или провайдер блокирует загрузку.",
        "es": "Ningún CDN devolvió datos. Tu red o proveedor puede estar bloqueando la descarga.",
        "de": "Kein CDN hat Daten geliefert. Dein Netzwerk oder Anbieter blockiert möglicherweise den Download.",
        "fr": "Aucun CDN n'a renvoyé de données. Votre réseau ou fournisseur bloque peut-être le téléchargement.",
    },
    "results.steam_path": {
        "en": "Steam → Settings → Downloads → Download Region → {region}",
        "ru": "Steam → Настройки → Загрузки → Регион загрузки → {region}",
        "es": "Steam → Configuración → Descargas → Región de descarga → {region}",
        "de": "Steam → Einstellungen → Downloads → Download-Region → {region}",
        "fr": "Steam → Paramètres → Téléchargements → Région de téléchargement → {region}",
    },
    "results.ping": {
        "en": "  •  ping {latency} ms",
        "ru": "  •  пинг {latency} мс",
        "es": "  •  ping {latency} ms",
        "de": "  •  Ping {latency} ms",
        "fr": "  •  ping {latency} ms",
    },
    "results.best_cdn": {
        "en": "Best CDN: {host}  •  {speed} Mbit/s",
        "ru": "Лучший CDN: {host}  •  {speed} Мбит/с",
        "es": "Mejor CDN: {host}  •  {speed} Mbit/s",
        "de": "Bestes CDN: {host}  •  {speed} Mbit/s",
        "fr": "Meilleur CDN : {host}  •  {speed} Mbit/s",
    },
    "results.best_region": {
        "en": "Best region: {region}  •  {speed} Mbit/s",
        "ru": "Лучший регион: {region}  •  {speed} Мбит/с",
        "es": "Mejor región: {region}  •  {speed} Mbit/s",
        "de": "Beste Region: {region}  •  {speed} Mbit/s",
        "fr": "Meilleure région : {region}  •  {speed} Mbit/s",
    },
    "col.place": {
        "en": "№",
        "ru": "№",
        "es": "N.º",
        "de": "Nr.",
        "fr": "N°",
    },
    "col.region": {
        "en": "Download region",
        "ru": "Регион загрузки",
        "es": "Región de descarga",
        "de": "Download-Region",
        "fr": "Région de téléchargement",
    },
    "col.speed": {
        "en": "Speed (Mbit/s)",
        "ru": "Скорость (Мбит/с)",
        "es": "Velocidad (Mbit/s)",
        "de": "Geschwindigkeit (Mbit/s)",
        "fr": "Vitesse (Mbit/s)",
    },
    "col.latency": {
        "en": "Ping (ms)",
        "ru": "Пинг (мс)",
        "es": "Ping (ms)",
        "de": "Ping (ms)",
        "fr": "Ping (ms)",
    },
    "col.host": {
        "en": "Best CDN",
        "ru": "Лучший CDN",
        "es": "Mejor CDN",
        "de": "Bestes CDN",
        "fr": "Meilleur CDN",
    },
    "close.running_title": {
        "en": "Test in progress",
        "ru": "Идёт проверка",
        "es": "Prueba en curso",
        "de": "Test läuft",
        "fr": "Test en cours",
    },
    "close.running_text": {
        "en": "Stop the test, delete temporary files, and exit?",
        "ru": "Остановить проверку, удалить временные файлы и выйти?",
        "es": "¿Detener la prueba, eliminar los archivos temporales y salir?",
        "de": "Test stoppen, temporäre Dateien löschen und beenden?",
        "fr": "Arrêter le test, supprimer les fichiers temporaires et quitter ?",
    },
    "close.stopping": {
        "en": "Stopping the test and deleting temporary files…",
        "ru": "Останавливаю проверку и удаляю временные файлы…",
        "es": "Deteniendo la prueba y eliminando los archivos temporales…",
        "de": "Test wird gestoppt und temporäre Dateien werden gelöscht…",
        "fr": "Arrêt du test et suppression des fichiers temporaires…",
    },
    "error.internal_title": {
        "en": "Internal error",
        "ru": "Внутренняя ошибка",
        "es": "Error interno",
        "de": "Interner Fehler",
        "fr": "Erreur interne",
    },
    "error.internal_text": {
        "en": "{type}: {value}\n\nDetails were written to the log:\n{log}",
        "ru": "{type}: {value}\n\nПодробности записаны в лог:\n{log}",
        "es": "{type}: {value}\n\nLos detalles se escribieron en el registro:\n{log}",
        "de": "{type}: {value}\n\nDetails wurden ins Protokoll geschrieben:\n{log}",
        "fr": "{type} : {value}\n\nLes détails ont été écrits dans le journal :\n{log}",
    },
    "main.python_required": {
        "en": "Python {required}+ is required, but {current} is running.",
        "ru": "Требуется Python {required}+, запущен {current}.",
        "es": "Se requiere Python {required}+, pero se está ejecutando {current}.",
        "de": "Python {required}+ ist erforderlich, aber {current} wird ausgeführt.",
        "fr": "Python {required}+ est requis, mais {current} est en cours d'exécution.",
    },
    "main.tkinter_missing": {
        "en": "Tkinter was not found. Install python3-tk (Linux) or reinstall Python with the Tcl/Tk component (Windows).",
        "ru": "Tkinter не найден. Установите python3-tk (Linux) или переустановите Python с компонентом Tcl/Tk (Windows).",
        "es": "No se encontró Tkinter. Instala python3-tk (Linux) o reinstala Python con el componente Tcl/Tk (Windows).",
        "de": "Tkinter wurde nicht gefunden. Installiere python3-tk (Linux) oder installiere Python mit der Tcl/Tk-Komponente neu (Windows).",
        "fr": "Tkinter est introuvable. Installez python3-tk (Linux) ou réinstallez Python avec le composant Tcl/Tk (Windows).",
    },
    "main.startup_error_title": {
        "en": "Startup error",
        "ru": "Ошибка запуска",
        "es": "Error de inicio",
        "de": "Startfehler",
        "fr": "Erreur de démarrage",
    },
    "main.startup_error_text": {
        "en": "{type}: {value}\n\nDetails:\n{log}",
        "ru": "{type}: {value}\n\nПодробности:\n{log}",
        "es": "{type}: {value}\n\nDetalles:\n{log}",
        "de": "{type}: {value}\n\nDetails:\n{log}",
        "fr": "{type} : {value}\n\nDétails :\n{log}",
    },
    "cli.description": {
        "en": "Steam Download Speed Tester",
        "ru": "Steam Download Speed Tester",
        "es": "Steam Download Speed Tester",
        "de": "Steam Download Speed Tester",
        "fr": "Steam Download Speed Tester",
    },
    "cli.lang_help": {
        "en": "Interface language: en, ru, es, de, fr (default: en).",
        "ru": "Язык интерфейса: en, ru, es, de, fr (по умолчанию: en).",
        "es": "Idioma de la interfaz: en, ru, es, de, fr (predeterminado: en).",
        "de": "Oberflächensprache: en, ru, es, de, fr (Standard: en).",
        "fr": "Langue de l'interface : en, ru, es, de, fr (par défaut : en).",
    },
    "cli.verbose_help": {
        "en": "Enable verbose logging.",
        "ru": "Подробное логирование.",
        "es": "Activar el registro detallado.",
        "de": "Ausführliche Protokollierung aktivieren.",
        "fr": "Activer la journalisation détaillée.",
    },
}

REGION_NAMES: dict[str, dict[str, str]] = {
    "Russia — Moscow": {
        "en": "Russia — Moscow",
        "ru": "Россия — Москва",
        "es": "Rusia — Moscú",
        "de": "Russland — Moskau",
        "fr": "Russie — Moscou",
    },
    "Russia — Saint Petersburg": {
        "en": "Russia — Saint Petersburg",
        "ru": "Россия — Санкт-Петербург",
        "es": "Rusia — San Petersburgo",
        "de": "Russland — Sankt Petersburg",
        "fr": "Russie — Saint-Pétersbourg",
    },
    "Russia — Yekaterinburg": {
        "en": "Russia — Yekaterinburg",
        "ru": "Россия — Екатеринбург",
        "es": "Rusia — Ekaterimburgo",
        "de": "Russland — Jekaterinburg",
        "fr": "Russie — Iekaterinbourg",
    },
    "Russia — Novosibirsk": {
        "en": "Russia — Novosibirsk",
        "ru": "Россия — Новосибирск",
        "es": "Rusia — Novosibirsk",
        "de": "Russland — Nowosibirsk",
        "fr": "Russie — Novossibirsk",
    },
    "Austria": {
        "en": "Austria",
        "ru": "Австрия",
        "es": "Austria",
        "de": "Österreich",
        "fr": "Autriche",
    },
    "Australia — Sydney": {
        "en": "Australia — Sydney",
        "ru": "Австралия — Сидней",
        "es": "Australia — Sídney",
        "de": "Australien — Sydney",
        "fr": "Australie — Sydney",
    },
    "Africa — East": {
        "en": "Africa — East",
        "ru": "Африка — восток",
        "es": "África — Este",
        "de": "Afrika — Ost",
        "fr": "Afrique — Est",
    },
    "Africa — West": {
        "en": "Africa — West",
        "ru": "Африка — запад",
        "es": "África — Oeste",
        "de": "Afrika — West",
        "fr": "Afrique — Ouest",
    },
    "Argentina": {
        "en": "Argentina",
        "ru": "Аргентина",
        "es": "Argentina",
        "de": "Argentinien",
        "fr": "Argentine",
    },
    "Brazil": {
        "en": "Brazil",
        "ru": "Бразилия",
        "es": "Brasil",
        "de": "Brasilien",
        "fr": "Brésil",
    },
    "United Kingdom — London": {
        "en": "United Kingdom — London",
        "ru": "Великобритания — Лондон",
        "es": "Reino Unido — Londres",
        "de": "Vereinigtes Königreich — London",
        "fr": "Royaume-Uni — Londres",
    },
    "Germany — Frankfurt": {
        "en": "Germany — Frankfurt",
        "ru": "Германия — Франкфурт",
        "es": "Alemania — Fráncfort",
        "de": "Deutschland — Frankfurt",
        "fr": "Allemagne — Francfort",
    },
    "Europe — West": {
        "en": "Europe — West",
        "ru": "Европа — запад",
        "es": "Europa — Oeste",
        "de": "Europa — West",
        "fr": "Europe — Ouest",
    },
    "Europe — East": {
        "en": "Europe — East",
        "ru": "Европа — восток",
        "es": "Europa — Este",
        "de": "Europa — Ost",
        "fr": "Europe — Est",
    },
    "India": {
        "en": "India",
        "ru": "Индия",
        "es": "India",
        "de": "Indien",
        "fr": "Inde",
    },
    "Canada — Toronto": {
        "en": "Canada — Toronto",
        "ru": "Канада — Торонто",
        "es": "Canadá — Toronto",
        "de": "Kanada — Toronto",
        "fr": "Canada — Toronto",
    },
    "China — Shanghai": {
        "en": "China — Shanghai",
        "ru": "Китай — Шанхай",
        "es": "China — Shanghái",
        "de": "China — Shanghai",
        "fr": "Chine — Shanghai",
    },
    "Netherlands — Amsterdam": {
        "en": "Netherlands — Amsterdam",
        "ru": "Нидерланды — Амстердам",
        "es": "Países Bajos — Ámsterdam",
        "de": "Niederlande — Amsterdam",
        "fr": "Pays-Bas — Amsterdam",
    },
    "Poland — Warsaw": {
        "en": "Poland — Warsaw",
        "ru": "Польша — Варшава",
        "es": "Polonia — Varsovia",
        "de": "Polen — Warschau",
        "fr": "Pologne — Varsovie",
    },
    "USA — New York": {
        "en": "USA — New York",
        "ru": "США — Нью-Йорк",
        "es": "EE. UU. — Nueva York",
        "de": "USA — New York",
        "fr": "États-Unis — New York",
    },
    "USA — Los Angeles": {
        "en": "USA — Los Angeles",
        "ru": "США — Лос-Анджелес",
        "es": "EE. UU. — Los Ángeles",
        "de": "USA — Los Angeles",
        "fr": "États-Unis — Los Angeles",
    },
    "USA — Chicago": {
        "en": "USA — Chicago",
        "ru": "США — Чикаго",
        "es": "EE. UU. — Chicago",
        "de": "USA — Chicago",
        "fr": "États-Unis — Chicago",
    },
    "Türkiye": {
        "en": "Türkiye",
        "ru": "Турция",
        "es": "Turquía",
        "de": "Türkei",
        "fr": "Turquie",
    },
    "Ukraine — Kyiv": {
        "en": "Ukraine — Kyiv",
        "ru": "Украина — Киев",
        "es": "Ucrania — Kiev",
        "de": "Ukraine — Kiew",
        "fr": "Ukraine — Kiev",
    },
    "Finland — Helsinki": {
        "en": "Finland — Helsinki",
        "ru": "Финляндия — Хельсинки",
        "es": "Finlandia — Helsinki",
        "de": "Finnland — Helsinki",
        "fr": "Finlande — Helsinki",
    },
    "France — Paris": {
        "en": "France — Paris",
        "ru": "Франция — Париж",
        "es": "Francia — París",
        "de": "Frankreich — Paris",
        "fr": "France — Paris",
    },
    "Czechia — Prague": {
        "en": "Czechia — Prague",
        "ru": "Чехия — Прага",
        "es": "Chequia — Praga",
        "de": "Tschechien — Prag",
        "fr": "Tchéquie — Prague",
    },
    "Switzerland — Zurich": {
        "en": "Switzerland — Zurich",
        "ru": "Швейцария — Цюрих",
        "es": "Suiza — Zúrich",
        "de": "Schweiz — Zürich",
        "fr": "Suisse — Zurich",
    },
    "Sweden — Stockholm": {
        "en": "Sweden — Stockholm",
        "ru": "Швеция — Стокгольм",
        "es": "Suecia — Estocolmo",
        "de": "Schweden — Stockholm",
        "fr": "Suède — Stockholm",
    },
    "South Korea — Seoul": {
        "en": "South Korea — Seoul",
        "ru": "Южная Корея — Сеул",
        "es": "Corea del Sur — Seúl",
        "de": "Südkorea — Seoul",
        "fr": "Corée du Sud — Séoul",
    },
    "Japan — Tokyo": {
        "en": "Japan — Tokyo",
        "ru": "Япония — Токио",
        "es": "Japón — Tokio",
        "de": "Japan — Tokio",
        "fr": "Japon — Tokyo",
    },
    "South Africa — Johannesburg": {
        "en": "South Africa — Johannesburg",
        "ru": "Южная Африка — Йоханнесбург",
        "es": "Sudáfrica — Johannesburgo",
        "de": "Südafrika — Johannesburg",
        "fr": "Afrique du Sud — Johannesbourg",
    },
    "Global CDN": {
        "en": "Global CDN",
        "ru": "Глобальные CDN",
        "es": "CDN global",
        "de": "Globales CDN",
        "fr": "CDN mondial",
    },
    "Steam service nodes": {
        "en": "Steam service nodes",
        "ru": "Служебные узлы Steam",
        "es": "Nodos de servicio de Steam",
        "de": "Steam-Dienstknoten",
        "fr": "Nœuds de service Steam",
    },
}

LEGACY_REGION_NAMES = {
    translations["ru"]: english
    for english, translations in REGION_NAMES.items()
    if "ru" in translations
}


def region(name: str | None) -> str:
    value = (name or "").strip()
    canonical = LEGACY_REGION_NAMES.get(value, value)
    entry = REGION_NAMES.get(canonical)
    if not entry:
        return value
    return entry.get(_current) or entry.get(DEFAULT_LANGUAGE) or value


def byte_units() -> tuple[str, str, str, str, str, str]:
    if _current == "ru":
        return ("Б", "КБ", "МБ", "ГБ", "ТБ", "ПБ")
    if _current == "fr":
        return ("o", "Ko", "Mo", "Go", "To", "Po")
    return ("B", "KB", "MB", "GB", "TB", "PB")
