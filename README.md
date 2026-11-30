# Steam Download Speed Tester

A desktop application for testing download speeds from Steam CDN servers.
Users select a drive, click **one button** — the program tests all Steam download region profiles, displays the best region and best CDN, and then deletes all temporary files.

The interface is built with **CustomTkinter** using a dark theme inspired by the Steam client.

![Application Screenshot](assets/screenshot.png)

---

## Features

- **One-click testing for all regions.** No need to manually select a country or server: the app automatically iterates through the entire catalog.
- **32 Steam region profiles** and **160 enabled CDN servers**.
- **Real downloads with disk writing**, not a simulated speed.
- **Clear recommendations:** best region, best CDN, speed, and ping.
- **Speed in Mbps** — the same units shown by Steam, ISPs, and Speedtest websites.
- **Total throughput** during testing and peak total speed afterward.
- **Automatic cleanup:** temporary files are deleted after the test, upon cancellation, and when the window is closed.
- **Disk check:** minimum free space requirement and a real write test before starting.
- **One-click cancellation** with proper thread termination and cleanup.
- **Retries and timeouts** for unstable connections.
- **Logs** with rotation for troubleshooting.
- **Ready-to-use Windows exe** in the `dist/` folder.

---

## How It Works

1. The app retrieves the list of available drives and checks the selected path.
2. Before starting, a temporary folder is created, and a real write test is performed.
3. Each CDN server downloads test data for a specified duration.
4. Bytes are written to disk, so the result accounts for both the network and drive speed.
5. Results are grouped by region: the fastest CDN is selected for each region.
6. Regions are sorted by speed, with the best one highlighted in green.
7. The temporary folder is deleted; settings and logs are saved separately.

The testing parameters are optimized for the average user and require no configuration:
**2 seconds per server, 1 repeat, 8 parallel threads, 1 retry on error, 128 KB blocks, minimum 512 MB free space.**

A full test usually takes **40–60 seconds**, depending on internet speed and latency to the CDN.

---

## Quick Start

### Pre-built exe (Windows)

1. Open the `dist/` folder.
2. Run `SteamDownloadSpeedTester.exe`.
3. Select a drive.
4. Click **"▶ TEST ALL REGIONS"**.
5. Wait for completion and check the recommendation.

No installation required. The app does not change Steam settings or require administrator rights.

### From source

Requirements: **Python 3.10+**, Tkinter, `requests`, `psutil`, `customtkinter`.

#### Windows

```bat
py -3.10 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
