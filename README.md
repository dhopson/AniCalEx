# AniCal

AniCal is a desktop app for tracking anime on Linux, macOS and Windows. It keeps a local library of shows and which episodes you've watched, imports your MyAnimeList list, shows when new episodes air in a calendar, and plays episodes through [`ani-cli`](https://github.com/pystardust/ani-cli), or through a link or program you choose.

**Status: 0.2.7.** Runs on Linux (GNOME), macOS (Apple Silicon and Intel) and Windows x64.

![AniCal on first launch: the setup wizard, with the mascot waving next to the welcome step](screenshots/setup-wizard.png)

## Features

- **Setup wizard.** On first launch, AniCal's mascot walks you through four short steps. You get a MyAnimeList client ID, log in or import a public list, and check for ani-cli and a video player, with the best one for your system suggested. Each program has an Install button that opens a terminal window for your system. Every step can be skipped, and Back works until you finish. Main menu → Set Up AniCal… opens it again, with what you've already set up filled in.
- **Staying logged in.** AniCal renews your MyAnimeList login by itself whenever it refreshes, so you should only have to allow it once, as long as you open AniCal at least every few weeks. If the login does expire, AniCal asks you to log in again in a popup that shows the client ID and account it will use, and lets you add or correct the client ID. Your password only ever goes to MyAnimeList's own site. Choose Not Now and a banner keeps the reminder, with your library and calendar still working as usual.
- **Local library.** You can add, edit and delete shows by hand. Episodes can be marked watched one at a time or all at once, with undo. The library can be searched, filtered and sorted. All of this works offline, with no account.
- **MyAnimeList import.** You can log in through your browser (OAuth with PKCE), or import a public list by username (see [Connecting MyAnimeList](#connecting-myanimelist)). Imports run when the app starts if the last successful sync was more than 24 hours ago, then once a day while the app runs, and on demand with <kbd>Ctrl</kbd>+<kbd>R</kbd>.
  - Imports bring in cover art and MAL list statuses.
  - Your edits to imported shows are kept as overrides, which you can revert.
  - MAL progress fills in watched episodes, but it never un-watches anything and never outranks what you marked locally.
  - AniCal never writes anything back to MAL.
- **Airing calendar.** Day, week and month views, plus an "Unwatched" list of episodes that have aired but you haven't marked watched.
  - Times come from [AniList](https://anilist.co), looked up by MAL ID for shows that are airing, upcoming or recently finished. When AniList has nothing for a show, AniCal estimates weekly times from MAL's broadcast slot and labels them as estimates.
  - You can set air dates yourself from a show's menu, either for one episode or weekly. Your dates override both sources.
  - Episodes are marked:
    - **Upcoming** before air time.
    - **Just aired** right after.
    - **Aired** once a configurable delay has passed, meaning the episode is probably watchable. Airing doesn't guarantee an episode is available.
    - **Delayed** when the source moved it later.
  - Shows that are airing but have no known date are listed rather than placed on a guessed date.
  - Times are stored in UTC and shown in your chosen time zone (default: the system's), with correct DST handling.
  - Optionally, the calendar can use English titles where MAL has them (Preferences → General → Use English Titles).
- **Playback.** Play buttons on the show page and in the calendar run `ani-cli` for that exact episode, and ani-cli plays it in the video player you choose: mpv or VLC, or IINA on macOS. AniCal suggests IINA on macOS, VLC on Windows and mpv on Linux. Until you choose, a new library uses the first of them it finds, in that order. A library from an earlier version stays on mpv until you change it.
  - The show page also has a "Play Episode N" button for the next unwatched episode that has aired.
- **MyAnimeList link.** On the page of a show with a MAL ID, clicking the cover opens the show on MyAnimeList.
  - Double-clicking a show in the library plays that same next episode, and double-clicking an aired episode in the calendar plays it. In the library and the calendar's lists a single click still opens the show; in the week view a single click does nothing.
  - **Catching up:** if you double-click an unwatched calendar episode (or press Enter on it in the week view) while an earlier aired episode of that show is unwatched, the earliest one plays instead, and a message says so. Seasons are separate shows on MyAnimeList, so this stays within the season. Watched episodes play as clicked, and so do the Play buttons and the context menu's Play. To turn it off, use Preferences → Playback → Catch Up From the Calendar.
  - Calendar episodes have a context menu (Play, Open Show, Mark Watched): right-click, or on a Mac Control-click or a two-finger tap. A long press works on touch screens, and the Menu key or Shift+F10 from the keyboard. Enter on a week-view episode plays it.
  - While ani-cli finds and starts the episode, a small card in the window's corner says what's playing. It closes when playback ends, or with its close button. To make it bigger, set Preferences → Playback → Playing Card Size to Large: the card is then centered and grows with the window, up to 75% of its width or height, whichever comes first.
  - **Finding the show:** if ani-cli's search finds several shows, AniCal asks which one is right and remembers the answer. Per show, you can change the search text, forget the chosen match, set an episode offset for differently numbered seasons, or choose sub or dub (show menu → Playback Settings…).
  - **Watched tracking:** AniCal asks the player how far playback got (mpv through a small script, VLC through its web interface on your own computer, IINA through its mpv's socket). If you play to the end or past 90%, the episode is marked watched, with Undo. If you stop earlier, or the player can't say, AniCal asks.
    - Launching an episode never marks it watched.
    - Automatic marking can be turned off in Preferences → Playback.
  - **Finding ani-cli and the player:** AniCal looks on your `PATH`, and also where Homebrew and the VLC and IINA apps (macOS) and scoop and VLC's installer (Windows) put them. On Windows it runs ani-cli through Git for Windows' Git Bash. Preferences → Playback lets you choose the player, shows what was found, and lets you set each location by hand.
  - **ani-cli's history:** shown as a hint ("Last launched: Episode 5"), because it records what was started, not what was finished. It is never applied automatically. AniCal never writes to it.
  - **Safety:** ani-cli runs without a shell, with the title as a single argument, and only one playback runs at a time. Clear messages cover a missing ani-cli, video player or Git Bash, an episode that isn't released yet, a search that finds nothing (with a button to change the search), and failures.
  - **Without ani-cli:** Preferences → Playback → Play With → Link or Command opens a web address or runs a program for the episode instead. `{title}`, `{query}`, `{episode}` and `{mal_id}` are filled in, for example `https://example.org/search?q={title}` or `vlc "/media/anime/{title}/{episode}.mkv"`. Values are URL-encoded in links, and commands run without a shell. AniCal can't tell how much you watched, so it offers "Mark Watched".
- **Notifications.** While AniCal runs, you're told once per episode when an episode you follow becomes probably available. Each notification has a **Play** button, and clicking the notification opens the show. More than three at once become a single summary that opens the Unwatched list.
  - They appear as native notifications on each system: GNOME's, macOS Notification Center, and Windows toasts.
  - Estimated times are never announced.
  - Nothing older than 12 hours is announced, so reopening the app after a break doesn't flood you.
  - You can turn notifications off in Preferences → General.
- **Backups.** A rolling set of four weekly backups is kept automatically. Preferences → Data can back up to any file or restore from one. The current library is saved before a restore, and older backups are upgraded. A backup made on one system can be restored on another.

## Install

### Linux (Arch / CachyOS)

Download `anical-<version>-1-any.pkg.tar.zst` from the [release page](https://github.com/dhopson/AniCalEx/releases/latest) and install it:

```sh
sudo pacman -U anical-<version>-1-any.pkg.tar.zst
```

Or build the package from this checkout:

```sh
cd packaging
makepkg -si      # pulls in python-build and python-installer
```

Either way, this installs the `anical` command, a desktop entry, the icon and AppStream metadata, so AniCal appears in GNOME's app grid. To remove it, run `sudo pacman -R anical`. Your library stays in `~/.local/share/anical/`.

On other distributions, [run it from source](#running-from-source).

For playback, install `ani-cli` and `mpv` (or `vlc`) from your distribution or from [ani-cli's instructions](https://github.com/pystardust/ani-cli).

### macOS

1. Download `AniCal-<version>-macos-arm64.dmg` (Apple Silicon) or `AniCal-<version>-macos-x86_64.dmg` (Intel) from the [release page](https://github.com/dhopson/AniCalEx/releases/latest). Open it and drag AniCal to Applications.
2. AniCal isn't notarized by Apple, so the first time, **right-click AniCal → Open → Open**. If macOS says the app is damaged, run `xattr -dr com.apple.quarantine /Applications/AniCal.app` in Terminal and try again.
3. For playback, install ani-cli from its own Homebrew tap (it isn't in Homebrew's main collection), and a video player. IINA is suggested; `mpv` or `vlc` work too:

   ```sh
   brew tap pystardust/ani-cli https://github.com/pystardust/ani-cli.git
   brew trust pystardust/ani-cli
   brew install ani-cli
   brew install --cask iina
   ```

   See [ani-cli's install notes](https://github.com/pystardust/ani-cli) for details.
4. Allow notifications when asked, so you hear about new episodes.

The app is signed ad hoc, so after an update macOS may ask once whether AniCal may use its Keychain item.

### Windows

1. Download `AniCal-<version>-windows-x64-setup.exe` from the [release page](https://github.com/dhopson/AniCalEx/releases/latest) and run it. It installs for your user only, so it needs no administrator rights. There's also `AniCal-<version>-windows-x64-portable.zip`, which runs from any folder.
2. AniCal isn't code-signed, so SmartScreen may warn. Choose **More info → Run anyway**.
3. For playback, follow the Windows part of [ani-cli's install instructions](https://github.com/pystardust/ani-cli):
   1. Install Git for Windows and [scoop](https://scoop.sh).
   2. Run `scoop bucket add extras`, then `scoop install ani-cli`.
   3. Install [VLC](https://www.videolan.org/vlc/), or mpv with `scoop install mpv`.

   You don't need ani-cli's Windows Terminal profile, because AniCal starts ani-cli itself.

Uninstalling (Settings → Apps) keeps your library in `%LOCALAPPDATA%\AniCal`.

## Connecting MyAnimeList

The setup wizard (main menu → Set Up AniCal…) walks through these steps. By hand:

1. Register a client ID at <https://myanimelist.net/apiconfig>:
   - App type: *other*
   - Redirect URL: exactly `http://localhost:8765/callback`
2. In AniCal, open **Preferences** (<kbd>Ctrl</kbd>+<kbd>,</kbd>) and paste the client ID into **Client ID**.
3. Either click **Log In**, or enter a public list's username.

Where the login token is stored:
- Linux: your desktop keyring (Secret Service).
- macOS: the Keychain.
- Windows: a file encrypted for your Windows user (DPAPI). Credential Manager can't hold a login this long.

Requests to MyAnimeList carry only the token or the client ID, plus your username when you import a public list.

AniList requests contain only the MAL and AniList IDs of shows in your library, with no account and no watch history. They are paced to stay inside AniList's rate limit.

## Keyboard shortcuts

The full list is under <kbd>Ctrl</kbd>+<kbd>?</kbd>. On macOS, use <kbd>⌘</kbd> instead of <kbd>Ctrl</kbd>.

| Shortcut | Action |
|---|---|
| <kbd>Ctrl</kbd>+<kbd>N</kbd> | Add a show |
| <kbd>Ctrl</kbd>+<kbd>F</kbd> | Search (or just start typing in the library) |
| <kbd>Ctrl</kbd>+<kbd>R</kbd> | Refresh |
| <kbd>Ctrl</kbd>+<kbd>1</kbd> / <kbd>2</kbd> | Switch to Calendar / Library |
| <kbd>Ctrl</kbd>+<kbd>Page Up</kbd> / <kbd>Page Down</kbd> | Move the calendar back / forward |
| <kbd>Ctrl</kbd>+<kbd>Home</kbd> | Jump to today |
| <kbd>Ctrl</kbd>+<kbd>,</kbd> | Preferences |
| <kbd>Ctrl</kbd>+<kbd>Q</kbd> | Quit |

## Data

| What | Linux | macOS | Windows |
|---|---|---|---|
| Library database (SQLite) | `~/.local/share/anical/anical.db` (`$XDG_DATA_HOME`) | `~/Library/Application Support/AniCal/anical.db` | `%LOCALAPPDATA%\AniCal\anical.db` |
| Automatic weekly backups (last 4) | `backups/` next to the database | same | same |
| Cover images (re-downloadable) | `~/.cache/anical/covers/` (`$XDG_CACHE_HOME`) | `~/Library/Caches/AniCal/covers/` | `%LOCALAPPDATA%\AniCal\cache\covers\` |
| MyAnimeList login token | desktop keyring, item "AniCal MyAnimeList login" | Keychain | `%LOCALAPPDATA%\AniCal\mal-login.bin`, encrypted |

Preferences → Data → Data Folder opens the library folder on any system.

Each schema migration runs in its own transaction. If the database already holds data, it is copied first, as `anical.db.pre-migration-<timestamp>.bak`. If the file is unreadable, or was written by a newer version of AniCal, the app shows an error and leaves the file untouched.

Backups are complete SQLite files, so any one of them can be restored from Preferences → Data. Before a restore, a copy of the current library is saved as `backups/anical-before-restore-*.db`.

## Privacy

Everything stays on your computer unless one of these applies:

| Service | What is sent | When |
|---|---|---|
| MyAnimeList | Your login token or the client ID; your username for a public list | Refreshes |
| AniList | MAL and AniList IDs of shows in your library | Refreshes |
| MyAnimeList's image server | Requests for cover images | New covers only |
| ani-cli | The search text and episode number | When you press Play (ani-cli then contacts its own sources) |
| Your link or command | Whatever your template includes: title, search text, episode number, MAL ID | When you press Play, if you chose Link or Command |

Watch history is never sent anywhere.

## Running from source

Requirements:

- Python 3.12 or newer.
- GTK 4, libadwaita 1.8 or newer, and PyGObject, from your distribution:
  - Arch / CachyOS: `pacman -S python-gobject gtk4 libadwaita`
  - Fedora: `dnf install python3-gobject gtk4 libadwaita`
  - Debian / Ubuntu: `apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` (check that the distribution's libadwaita is 1.8 or newer)
- For playback: [`ani-cli`](https://github.com/pystardust/ani-cli) (tested with 5.1.0, 5.1.6 and 5.2.0), and mpv, VLC or (on macOS) IINA.

```sh
python3 -m venv --system-site-packages .venv   # system site packages expose the distro's `gi`
.venv/bin/pip install -e '.[dev]' --config-settings editable_mode=compat   # wins over an installed AniCal
.venv/bin/anical                               # or: .venv/bin/python -m anical
.venv/bin/python -m pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .   # lint and formatting (settings in pyproject.toml)
```

If you set `ANICAL_DATA_DIR=/some/dir`, the app uses a separate library there, which is useful when testing.

UI smoke tests (`tests/test_ui_smoke.py`) build the real widgets and are skipped when no display is available. The other tests are headless.

## Building

PyInstaller can't build for another system, so each build runs on the system it's for. All of them freeze the same recipe, `packaging/pyinstaller/anical.spec`. Each script installs what it can, says what's missing, and ends by starting the built app in self-test mode (a window opens for a few seconds). Results go to `dist/` and `out/`.

- **Linux (Arch package):** `cd packaging && makepkg -si`.
- **macOS:** `packaging/macos/build.sh` builds `AniCal.app`, signs it ad hoc, and makes `out/AniCal-VERSION-macos-ARCH.dmg`. It builds for the Mac it runs on, and installs the GTK stack if missing:
  - Apple Silicon needs [Homebrew](https://brew.sh).
  - Intel needs [MacPorts](https://www.macports.org/install.php), and asks for your password to install with it. Its GTK 4 is compiled with the native macOS backend, which takes a while the first time.
  - Intel builds switched from Homebrew to MacPorts in 0.2.8. Homebrew stopped building packages for Intel Macs in September 2026, so a Homebrew build compiles every GTK library from source.
  - `--screenshots` also saves a screenshot and report of each setup wizard step and of Preferences.
- **Windows:** `powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1` makes `out\AniCal-VERSION-windows-x64-setup.exe` and a portable zip.
  - Install these once: MSYS2 (`winget install MSYS2.MSYS2`), Python from python.org for the toast helper (`winget install Python.Python.3.13`), and Inno Setup 6 (`winget install JRSoftware.InnoSetup`). The script installs the GTK stack into MSYS2 itself.
  - The self-test runs the built folder, not an installed copy, so an AniCal you already installed is left alone. `-Screenshots` also saves each setup wizard step.

`ANICAL_SELFTEST=report.json` makes any build check itself, write a report and quit.

GitHub Actions runs the same builds on every push to `main` and every pull request, after linting and testing, with one workflow per system (`.github/workflows/linux.yml`, `macos.yml` and `windows.yml`). It also tests each build with the build tools hidden, and on Windows drives the real ani-cli against a fake site (`packaging/ci/anicli_harness.py`).

**Releasing:** the version is set in one place, `anical/__init__.py`; `pyproject.toml` and the PKGBUILD read it from there. Change it, add a `<release>` entry with the date and a sentence about what changed at the top of `packaging/io.github.dhopson.AniCal.metainfo.xml` (software centres show it as release notes; a test checks it matches), commit and push, then push a matching tag, for example `git tag v0.2.1 && git push origin v0.2.1`. The release workflow (`.github/workflows/release.yml`) checks the tag matches the version, runs all three systems' workflows, and only when every one passes makes a draft GitHub Release with all the downloads and `SHA256SUMS.txt` (`packaging/ci/release_draft.sh`). Check the draft and publish it by hand. If any system fails, no release is made.

## Layout

```
anical/
  app.py            Adw.Application and start-up
  selftest.py       build checks run inside the app (ANICAL_SELFTEST)
  domain/           typed models and pure rules (validation, search, calendar ranges, schedule projection, playback); no GTK
  db/               connection, migrations/NNN_*.sql, repositories, MAL list import (all SQL lives here)
  net/              tiny stdlib HTTP client behind a protocol (faked in tests)
  providers/        MyAnimeList and AniList API clients with response validation
  auth/             MAL OAuth (PKCE plain, loopback receiver) and libsecret token storage
  sync/             worker-thread fetchers (MAL list, AniList schedules) and cover cache
  platform/         per-OS paths, login storage, notifications, time zone, and finding ani-cli/video players/Git Bash
  playback/         helpers given to ani-cli: picker (anical-pick), player shim (anical-mpv), mpv progress script
  ui/               window, calendar and library views, show page, dialogs, preferences, refresh controller
  data/icons/       app icon (full colour and symbolic)
  data/setup/       the setup wizard's mascot and per-system install scripts
  data/login/       the mascot's typing animation for the login popup
  data/playing/     the Playing episode card's animation (one sprite sheet)
packaging/
  PKGBUILD, *.desktop, *.metainfo.xml   Arch package and Linux desktop integration
  art/mascot.json   how the mascot art was made (ComfyUI models, prompts, seeds)
  pyinstaller/      the macOS and Windows build recipe
  macos/            build script (build.sh) and .icns icon script
  windows/          build script (build.ps1), Inno Setup installer, toast helper recipe, .ico script
  ci/               self-test runner and ani-cli harness used by CI
screenshots/        images used in this README
tests/              pytest
```

## License

MIT. See `LICENSE`. AniCal runs ani-cli as a separate program and includes none of its code.

---

**Build status** (`main`):

| Linux | macOS | Windows |
|:-:|:-:|:-:|
| [![Linux build](https://github.com/dhopson/AniCalEx/actions/workflows/linux.yml/badge.svg?branch=main)](https://github.com/dhopson/AniCalEx/actions/workflows/linux.yml) | [![macOS build](https://github.com/dhopson/AniCalEx/actions/workflows/macos.yml/badge.svg?branch=main)](https://github.com/dhopson/AniCalEx/actions/workflows/macos.yml) | [![Windows build](https://github.com/dhopson/AniCalEx/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/dhopson/AniCalEx/actions/workflows/windows.yml) |
