<div align="center">

![PhoneMirror](assets/banner.png)

# PhoneMirror

**Mirror & control your Android phone from your Windows PC — in a clean, phone‑shaped window. Or run a private Android tablet desktop with DeX mode.**

[![Version](https://img.shields.io/badge/version-1.2.0-3ddc84?style=flat-square)](https://github.com/Shishir-ip/PhoneMirror/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0078d6?style=flat-square&logo=windows)](https://github.com/Shishir-ip/PhoneMirror/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)
[![Downloads](https://img.shields.io/github/downloads/Shishir-ip/PhoneMirror/total?style=flat-square&color=3ddc84)](https://github.com/Shishir-ip/PhoneMirror/releases)

<br>

[![Download Portable](https://img.shields.io/badge/⬇%20Download-Portable%20EXE-2ea44f?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/Shishir-ip/PhoneMirror/releases/latest/download/PhoneMirror-Portable.exe)
&nbsp;
[![Download Installer](https://img.shields.io/badge/⬇%20Download-Installer%20EXE-0078d6?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/Shishir-ip/PhoneMirror/releases/latest/download/PhoneMirror-Setup.exe)

<sub>**Portable** — one file, double‑click to run, nothing to install. &nbsp;·&nbsp; **Installer** — adds Start‑menu / desktop shortcuts and an uninstaller.</sub>

</div>

---

## What is PhoneMirror?

PhoneMirror turns your Windows PC into a screen for your Android phone. Plug in a USB cable (or connect over Wi‑Fi), pick your phone, and choose how to use it:

- **Mirror Mode** — the phone's real screen appears in a rounded, phone‑shaped window that you control with mouse and keyboard.
- **DeX mode** — a private Android **tablet desktop** opens on your PC. Apps run there in a native tablet layout while your phone's own screen stays free for anything else.

It bundles everything it needs ([scrcpy](https://github.com/Genymobile/scrcpy) + ADB) inside a single executable, so there is nothing to configure and no separate tools to install.

<div align="center">
<img src="assets/screenshot_mirror.png" width="300" alt="Phone mirror window with controls">
&nbsp;&nbsp;
<img src="assets/screenshot_dex.png" width="430" alt="DeX mode — Android tablet desktop">
</div>

## What's new in v1.2.0

- 🖥️ **DeX mode** — a private Android tablet desktop on a virtual display. Real Android home screen, wallpaper and app drawer; apps open in a **landscape tablet layout**, not the tall phone look. Your phone stays completely free — use it for anything while apps run on the PC. Full navigation buttons, fullscreen, and the same floating controls.
- 🎛️ **Two modes on every device card** — **Mirror Mode** and **DeX mode** buttons, each with a hover tooltip explaining what it does.
- 🔍 **Wireless auto‑discovery** — the Wi‑Fi dialog now scans the network (ADB mDNS) and lists wireless‑debugging phones automatically; just tap **Connect**, no typing IP:port.
- 🏷️ **Device nicknames** — rename any phone (e.g. "M2101K7AI" → "My Xiaomi"); the name shows on the card and window.
- 🎨 **Appearance+** — accent **color picker**, **button‑bar side** (left/right), and a **corner‑roundness slider**, on top of theme / opacity / button size / border.
- ♻️ **Reset to defaults** — one button restores audio, appearance and hotkeys (nicknames are kept).
- 🧭 **Navigation bar layout fixed** — buttons are never cut off, even at the Large button size.

<details>
<summary><b>v1.1.0 highlights</b></summary>

- 📶 Wireless mode (quick connect via USB, or Android 11+ wireless‑debugging pairing) with guided setup.
- 📦 Drag & drop: APKs install automatically; photos/videos/files push to the phone's Download folder.
- 🔋 Live battery & charging status on device cards.
- ⌨️ Customizable hotkeys (Power, Volume, Rotate, Screen‑off).
- 🎨 Appearance settings: dark/light theme, bar opacity, button size, window border.
</details>

## Features

- 📱 **Phone‑shaped window** — edge‑to‑edge rounded screen, no black borders, locked to your phone's exact aspect ratio. Resize from the curved corner handle, move it anywhere, pin it on top, or go fullscreen.
- 🖥️ **DeX mode (tablet desktop)** — a virtual display runs a real Android launcher; open apps from the drawer and they render in tablet layout. The phone's physical screen is untouched.
- 🔌 **Live detection, USB & Wi‑Fi** — phones appear automatically with model, brand, Android version and battery. Open several phones at once, in either mode.
- 🎮 **Hardware buttons** — a slim floating bar (toggle with the › arrow): Power / wake, Volume ±, Back, Home, Recents, Rotate and Screen‑off. In DeX the buttons drive the tablet desktop.
- 🔊 **Audio routing** — sound on the **phone** (default) or on your **PC** (Android 11+). Switch anytime; applies instantly.
- 🌙 **Screen off while mirroring** — keep using the phone on your PC with its physical display off; the state survives audio switches and reconnects.
- 📦 **Drag & drop** — APKs install automatically; other files land in the phone's Download folder.
- ⌨️ **Hotkeys** — global shortcuts while a mirror is in front, fully remappable.
- 🎨 **Make it yours** — theme, accent color, opacity, button size, bar side, corner roundness and border style.
- 🔄 **Auto‑reconnect** — unplug and the window closes cleanly; plug back in and reopen. A dropped stream recovers by itself.
- 🛠️ **Guided setup** — step‑by‑step USB‑debugging and wireless‑pairing instructions when nothing is detected.
- ⬆️ **Built‑in updater** — Settings → About → *Check for update* downloads and installs new releases from GitHub.

## Screenshots

| Device picker (two modes) | DeX tablet desktop |
|:---:|:---:|
| <img src="assets/screenshot_picker.png" width="300"> | <img src="assets/screenshot_dex.png" width="430"> |

| Settings | Wi‑Fi connect + auto‑discovery |
|:---:|:---:|
| <img src="assets/screenshot_settings.png" width="300"> | <img src="assets/screenshot_wifi.png" width="340"> |

## Requirements

- Windows 10 or 11 (64‑bit).
- An Android phone with **USB debugging** enabled.
- A USB **data** cable (not charge‑only) — or the same Wi‑Fi network for wireless mode.
- **DeX mode:** Android **10+** (works best on Android 11+). A few apps that refuse secondary displays may not cooperate.
- For PC audio playback: Android **11 or newer** (older phones keep sound on the phone).

## Setup (one time)

1. On the phone: **Settings → About phone** → tap **Build number** 7 times to enable Developer options.
2. **Settings → System → Developer options** → turn on **USB debugging**.
3. Connect the phone with a USB cable. If asked, choose **File transfer** mode.
4. On the phone prompt *"Allow USB debugging?"* tick **Always allow** and tap **Allow**.

PhoneMirror detects the phone automatically — click **Mirror Mode** or **DeX mode**.

### Wireless (optional)

Open **📶 Wi‑Fi** in the picker. The phone and PC must be on the **same Wi‑Fi network**.

- **Auto‑discovery (easiest, Android 11+):** turn on **Developer options → Wireless debugging** on the phone. PhoneMirror scans the network and lists it under *Auto‑discovered devices* — tap **Connect**.
- **Quick connect (any Android):** keep the USB cable plugged in, pick the phone and tap **Go wireless**; unplug once connected.
- **Manual pairing (Android 11+):** Wireless debugging → **Pair device with pairing code**; enter the IP:port and code in PhoneMirror, tap **Pair**, then connect with the IP:port from the main Wireless debugging screen.

> Tip: keep the phone's screen awake while connecting — some phones doze Wi‑Fi when the screen sleeps. PhoneMirror wakes it and retries automatically.

## Usage

- **Mirror Mode / DeX mode** on the device card start the respective window; **Focus** brings an open window to the front; **Stop mirroring** ends it.
- **Rename** a device from its card to give it a nickname.
- **Move** the window by dragging its border, or **Alt + drag** anywhere on the screen.
- **Resize** by dragging the white curved handle at the top‑right corner (keeps the screen ratio).
- **›** arrow shows/hides the hardware button bar; **⛶** toggles fullscreen; **📌** pins the window on top.
- **🌙 / ☀** turns the phone's physical screen off / on while mirroring continues.
- **📱 / 🔊** switches audio between the phone and the PC.
- **Drag & drop** an APK onto the window to install it, or any file to copy it to the phone's Download folder.
- **DeX mode:** use the Android home screen / app drawer inside the window to launch apps; they run in tablet layout while your phone stays free.

### Default hotkeys (active while a mirror is in front)

| Key | Action |
|:---:|---|
| **F1** | Power / wake |
| **F2** | Volume up |
| **F3** | Volume down |
| **F4** | Rotate screen |
| **F5** | Screen off / on |

Remap any of them in **Settings → Hotkeys** (click a key button, then press the new key).

### Appearance

**Settings → Appearance**: dark/light theme, **accent color**, control‑bar opacity, button size (S/M/L), **button‑bar side** (left/right), **corner roundness**, and the phone‑window border (width + color). Changes apply live to every open window. **Reset all settings to defaults** restores everything (nicknames are kept).

> Audio routing and the screen‑off toggle briefly reconnect the stream — this is normal.

## Build from source

PhoneMirror is a single Python file ([`app.py`](app.py)) built with PySide6 and packaged with PyInstaller.

```bat
pip install PySide6 pyinstaller
:: put the scrcpy win64 files (scrcpy.exe, adb.exe, etc.) in a folder named "scrcpy"
pyinstaller --noconfirm --onefile --windowed --name PhoneMirror ^
  --icon icon.ico --add-data "scrcpy;scrcpy" app.py
```

To build the installer, compile [`installer/PhoneMirror.iss`](installer/PhoneMirror.iss) with [Inno Setup](https://jrsoftware.org/isinfo.php) (it picks up `dist\PhoneMirror.exe` produced above).

## Credits

- Developer: **Shishir** — [@Shishir-ip](https://github.com/Shishir-ip)
- Built on top of [scrcpy](https://github.com/Genymobile/scrcpy) by Genymobile and the Android Open Source Project.

## License

Released under the [MIT License](LICENSE). Bundled scrcpy/ADB are licensed under the Apache License 2.0.