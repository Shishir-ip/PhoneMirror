<div align="center">

![PhoneMirror](assets/banner.png)

# PhoneMirror

**Mirror & control your Android phone from your Windows PC — in a clean, phone‑shaped window.**

[![Version](https://img.shields.io/badge/version-1.1.0-3ddc84?style=flat-square)](https://github.com/Shishir-ip/PhoneMirror/releases/latest)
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

PhoneMirror turns your Windows PC into a screen for your Android phone. Plug in a USB cable (or connect over Wi‑Fi), pick your phone, and its screen appears in a rounded, phone‑shaped window that you can control with your mouse and keyboard — no touching the phone required.

It bundles everything it needs ([scrcpy](https://github.com/Genymobile/scrcpy) + ADB) inside a single executable, so there is nothing to configure and no separate tools to install.

<div align="center">
<img src="assets/screenshot_mirror.png" width="360" alt="Phone mirror window with controls">
</div>

## What's new in v1.1.0

- 📶 **Wireless mode** — mirror over Wi‑Fi, no cable needed (quick connect via USB, or Android 11+ wireless‑debugging pairing). Guided setup built in.
- 📦 **Drag & drop install** — drop an **APK** onto the phone window to install it; drop photos/videos/files to push them to the phone's Download folder.
- 🔋 **Battery & status on device cards** — live battery level and charging state for every connected phone.
- ⌨️ **Customizable hotkeys** — control Power, Volume, Rotate and Screen‑off from your keyboard; remap any of them in Settings.
- 🎨 **Appearance settings** — dark/light theme, control‑bar opacity, button size, and a customizable phone‑window border (width + color).

## Features

- 📱 **Phone‑shaped window** — edge‑to‑edge rounded screen, no black borders, locked to your phone's exact aspect ratio. Resize from the curved corner handle, move it anywhere, pin it on top, or go fullscreen.
- 🔌 **Live detection, USB & Wi‑Fi** — connected phones appear automatically with model, brand, Android version and battery. Open several phones at once.
- 🎮 **Hardware buttons** — a slim floating bar (toggle it with the › arrow) gives you Power / wake, Volume ±, Back, Home, Recents, Rotate and a Screen‑off toggle.
- 🔊 **Audio routing** — choose whether sound plays on the **phone** (default) or on your **PC** (Android 11+). Switch anytime from Settings or the button bar — applies instantly.
- 🌙 **Screen off while mirroring** — keep using the phone on your PC with the phone's physical display turned off. The state survives audio switches and reconnects.
- 📦 **Drag & drop** — APKs install automatically; other files land in the phone's Download folder.
- ⌨️ **Hotkeys** — global shortcuts while a mirror is in front, fully remappable.
- 🎨 **Make it yours** — theme, opacity, button size and border style in Settings.
- 🔄 **Auto‑reconnect** — if the cable is unplugged the window closes cleanly; plug back in and reopen. If the stream drops it recovers by itself.
- 🛠️ **Guided setup** — step‑by‑step instructions for USB debugging and for wireless pairing when nothing is detected.
- ⬆️ **Built‑in updater** — Settings → About → *Check for update* downloads and installs new releases from GitHub.

## Screenshots

| Device picker | Mirror + controls | Settings | Wi‑Fi connect |
|:---:|:---:|:---:|:---:|
| <img src="assets/screenshot_picker.png" width="270"> | <img src="assets/screenshot_mirror.png" width="215"> | <img src="assets/screenshot_settings.png" width="215"> | <img src="assets/screenshot_wifi.png" width="240"> |

## Requirements

- Windows 10 or 11 (64‑bit).
- An Android phone with **USB debugging** enabled.
- A USB **data** cable (not a charge‑only cable) — or the same Wi‑Fi network for wireless mode.
- For PC audio playback: Android **11 or newer** (older phones keep sound on the phone).

## Setup (one time)

1. On the phone: **Settings → About phone** → tap **Build number** 7 times to enable Developer options.
2. **Settings → System → Developer options** → turn on **USB debugging**.
3. Connect the phone with a USB cable. If asked, choose **File transfer** mode.
4. On the phone prompt *"Allow USB debugging?"* tick **Always allow** and tap **Allow**.

PhoneMirror detects the phone automatically — click **Open mirror**.

### Wireless (optional)

Open **📶 Wi‑Fi** in the picker. Two ways to connect — the phone and PC must be on the **same Wi‑Fi network**:

1. **Quick connect (any Android, easiest):** keep the USB cable plugged in, pick the phone in the Wi‑Fi dialog and tap **Go wireless**. Once it shows as connected you can unplug the cable.
2. **Wireless debugging (Android 11+, no cable at all):** on the phone go to **Developer options → Wireless debugging** → turn it on → **Pair device with pairing code**. Enter the IP:port and code shown there in PhoneMirror and tap **Pair**, then connect using the IP:port on the main Wireless debugging screen.

> Tip: keep the phone's screen awake while connecting — some phones doze Wi‑Fi when the screen sleeps. PhoneMirror wakes it and retries automatically.

## Usage

- **Open / focus** a phone from the device card; **Stop mirroring** ends the stream.
- **Move** the window by dragging its border, or **Alt + drag** anywhere on the screen.
- **Resize** by dragging the white curved handle at the top‑right corner (keeps the screen ratio).
- **›** arrow shows/hides the hardware button bar; **⛶** toggles fullscreen; **📌** pins the window on top.
- **🌙 / ☀** turns the phone's physical screen off / on while mirroring continues.
- **📱 / 🔊** switches audio between the phone and the PC.
- **Drag & drop** an APK onto the phone window to install it, or drop any file to copy it to the phone's Download folder.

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

**Settings → Appearance**: dark/light theme, control‑bar opacity, button size (S/M/L), and the phone‑window border (width + color). Changes apply live to every open mirror.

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
