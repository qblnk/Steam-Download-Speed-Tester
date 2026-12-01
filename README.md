# Steam Download Speed Tester

A desktop application for checking download speed from Steam CDN servers.
Pick a disk, press **one button**, and the app tests every Steam download region
profile, shows the best region and the best CDN, then deletes all temporary files.

The interface is built with **CustomTkinter** in a dark Steam-inspired style and
is available in **English, Russian, Spanish, German and French**.

![Application screenshot](assets/screenshot.png)

---

## Features

- **Check every region with one button.** No need to choose a country or server
  manually: the app walks the whole catalogue by itself.
- **32 Steam region profiles** and **160 enabled CDN servers**.
- **Real downloads written to disk**, not a simulated speed value.
- **Clear recommendation:** best region, best CDN, speed and ping.
- **Speed in Mbit/s** — the same unit used by Steam, ISPs and Speedtest.
- **Total throughput** during the test and peak aggregate throughput afterwards.
- **Five-language interface:** English (default), Russian, Spanish, German and
  French. Switch languages directly in the app or with a CLI flag.
- **Automatic cleanup:** temporary files are removed after the test, on cancel
  and when the window is closed.
- **Disk validation:** minimum free space and a real write test before start.
- **One-click cancel** with correct thread shutdown and cleanup.
- **Retries and timeouts** for unstable connections.
- **Rotating logs** for troubleshooting.
- **Ready-to-run Windows exe** in the `dist/` folder.

---

## How it works

1. The app lists available disks and validates the selected path.
2. A temporary folder is created and a real write test is performed.
3. Each CDN server downloads test data for the configured duration.
4. Bytes are written to disk, so the result reflects both network and drive
   speed.
5. Results are grouped by region: the fastest CDN is selected for each region.
6. Regions are sorted by speed and the best one is highlighted in green.
7. The temporary folder is deleted; settings and logs are stored separately.

The test parameters are tuned for regular users and need no configuration:
**2 seconds per server, 1 repeat, 8 parallel workers, 1 retry on error, 128 KB
chunks, at least 512 MB of free space.**

A full test usually takes **40–60 seconds**, depending on internet speed and
latency to the CDN.

---

## Quick start

### Ready-made exe (Windows)

1. Open the `dist/` folder.
2. Run `SteamDownloadSpeedTester.exe`.
3. Choose a disk.
4. Press **“▶ CHECK ALL REGIONS”**.
5. Wait for the test to finish and read the recommendation.

No installation is required. The app does not change Steam settings and does
not require administrator rights.

### From source

Requirements: **Python 3.10+**, Tkinter, `requests`, `psutil`, `customtkinter`.

#### Windows

```bat
py -3.10 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Tkinter ships with the standard Python installer for Windows. If it is missing,
reinstall Python with the **tcl/tk and IDLE** component.

#### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
sudo apt install python3-tk   # Debian/Ubuntu, if Tkinter is not installed
python main.py
```

#### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

---

## Usage

1. Launch the application.
2. Choose the disk or folder where the app will temporarily download test data.
   Press **“Browse…”** to select any folder.
3. Press **“▶ CHECK ALL REGIONS”**.
4. Follow the progress, the current server and the total throughput.
5. The **“Recommendation”** section shows the best region and the best CDN.
   Copy the region with the **“Copy region”** button.
6. Below is the region ranking: speed, ping and the best CDN for each profile.
7. The **“Stop”** button interrupts the test and starts cleanup.

All temporary files are created in a hidden folder on the selected disk and are
deleted automatically. Before starting, the app verifies that at least
**512 MB** of free space is available and that writing is actually possible.

### Language selection

- **GUI:** use the small button in the top-left corner. It shows the current
  language code (`EN`, `RU`, `ES`, `DE`, `FR`); click it to open a compact
  dropdown.
- **CLI:** pass `--lang` (or `--language`) with one of `en`, `ru`, `es`, `de`,
  `fr`:

```bat
SteamDownloadSpeedTester.exe --lang de
python main.py --lang fr
```

The selected language is saved and restored on the next launch. New installs
start in **English**. Precedence: CLI argument, saved setting, English default.

---

## Reading the results

| Field | Meaning |
|---|---|
| **Download region** | Steam region profile used for the measurement. |
| **Speed (Mbit/s)** | Bytes received × 8 / measurement time. 1 Mbit/s = 1,000,000 bit/s. |
| **Ping (ms)** | Minimum CDN response latency during the test. |
| **Best CDN** | Fastest host within that region. |

The speed in the table is the result of **one stream** per CDN. Steam opens
several connections at once when downloading, so its total speed can be higher.
During the test the app shows the **total throughput** across all parallel
measurements and remembers the peak value — the closest reference to what you
will see in Steam.

Example: 16.67 MB/s is about **133 Mbit/s** (16.67 × 8). If Steam shows around
300 Mbit/s, it downloads with multiple streams, so the aggregate speed is higher
than a single measurement.

Speed depends on the ISP, Wi-Fi, VPN, antivirus, background downloads and
current CDN load. For a more reliable estimate, run the test 2–3 times at
different times.

---

## Important limitation

Valve does not publish a complete list of regional CDN addresses. Since roughly
2024, the “Download Region” setting in Steam **does not control CDN selection
directly**: the client picks the nearest node via DNS/Anycast and geolocation.

That is why the app works like this:

- it measures the real speed of public Steam CDN hosts;
- it groups results by Steam region profiles and shows the best profile;
- it states clearly in the interface that the final region is set in Steam
  manually, while the CDN may be selected automatically by the client.

This is not an official Valve tool. The app does not bypass authorization, does
not download paid content and does not modify Steam settings.

---

## Building the exe (Windows)

```bat
python -m pip install --upgrade pyinstaller
pyinstaller --noconfirm --clean --windowed --onefile ^
  --name SteamDownloadSpeedTester ^
  --icon "assets\icon.ico" ^
  --collect-all customtkinter ^
  --add-data "servers.json;." ^
  --add-data "assets\icon.ico;assets" ^
  main.py
```

The finished file is `dist\SteamDownloadSpeedTester.exe`. You can also run
`build_exe.bat`, which installs PyInstaller and builds the app.

For Linux/macOS, replace the separator in `--add-data` with `:`.

If the exe does not start, build without `--windowed` to see the console
traceback.

---

## Publishing on GitHub

1. Create an empty repository on GitHub.
2. Upload the contents of this folder: source files, `assets/`, documentation
   and `dist/`.
3. Make sure `__pycache__/`, `.venv/` and `build/` are not included — they are
   already listed in `.gitignore`.
4. The finished exe is about 36 MB. If the GitHub web interface rejects a file
   of that size, use GitHub Desktop or `git push`, or attach the exe to the
   **Releases** section.

---

## Project structure

| File | Purpose |
|---|---|
| `main.py` | Entry point: CLI arguments, DPI, logging, error handling. |
| `gui.py` | Interface: disk, one button, recommendation, results table, language selector. |
| `i18n.py` | Translations for five languages, region names and byte units. |
| `speedtest.py` | Background measurement engine, retries, disk writes, events. |
| `servers.py` | Region and CDN catalogue model, `servers.json` handling. |
| `disk_utils.py` | Disk list, write and free-space checks, temporary folder. |
| `config.py` | Paths, settings, log rotation, atomic writes. |
| `servers.json` | 32 region profiles and 192 CDN entries (160 enabled). |
| `assets/` | Application icon and screenshot. |
| `requirements.txt` | Python dependencies. |
| `build_exe.bat` | Windows exe build. |
| `SteamDownloadSpeedTester.spec` | PyInstaller configuration. |
| `dist/` | Ready-made `SteamDownloadSpeedTester.exe`. |

---

## Where settings and logs are stored

- Windows: `%APPDATA%\SteamDownloadSpeedTester\`
- macOS: `~/Library/Application Support/SteamDownloadSpeedTester/`
- Linux: `~/.local/share/SteamDownloadSpeedTester/`

They contain `settings.json` (selected disk, window size and language) and a
rotating `logs/` folder. The server catalogue `servers.json` sits next to
`main.py`; the built exe uses its embedded copy.

---

## FAQ

**Why is the speed lower than in Steam?**
The app measures one stream per CDN, while Steam downloads with several
connections. Look at the total throughput and peak aggregate speed, and run the
test several times.

**Why do some servers return no result?**
A CDN may be unreachable from your network, respond slowly or block requests.
The app retries, and errors do not affect the other measurements.

**Do I need a VPN?**
No. A VPN can change the route to the CDN and distort the result.

**Is it safe?**
The app downloads only public Steam test files, writes them to a temporary
folder and deletes them after the test. It does not touch Steam files and does
not require authorization.

**Can I run it on Linux or macOS?**
Yes, from source. The ready-made exe is built for Windows.

---

## License

MIT. See the [LICENSE](LICENSE) file for details.

Steam and the Steam logo are trademarks of Valve Corporation. This project is
not affiliated with or endorsed by Valve.

## Поддержка
TNmT4JFVhDvGCQEvYdh68ZYkNfJBy7BAts USDT TRC20
