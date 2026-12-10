#!/bin/bash
# Builds AniCal for macOS on this Mac: AniCal.app (signed ad hoc) and a .dmg,
# then starts a copy of the app in self-test mode. The same steps as the macos
# build job in .github/workflows/macos.yml. Run from anywhere:
#
#   packaging/macos/build.sh [--skip-selftest] [--screenshots]
#
# --screenshots  also opens each setup wizard step and Preferences, and saves a
#                screenshot and report of each.
#
# Builds for the Mac it runs on, with GTK from Homebrew on Apple Silicon and from
# MacPorts on Intel, and installs the GTK stack if missing. Intel uses MacPorts
# because Homebrew stopped building Intel bottles in September 2026, so every
# GTK library would compile from source. Writes:
#   dist/macos-ARCH/AniCal.app
#   out/AniCal-VERSION-macos-ARCH.dmg
#   out/macos-ARCH-selftest/          (report.json, report.log, screenshot.png)
set -euo pipefail

arch="$(uname -m)"
selftest=1
screenshots=0
while [ $# -gt 0 ]; do
    case "$1" in
        --skip-selftest) selftest=0; shift ;;
        --screenshots) screenshots=1; shift ;;
        -h|--help) awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"; exit 0 ;;
        *) echo "Unknown option: $1 (see --help)" >&2; exit 2 ;;
    esac
done

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
die() { printf '\n\033[1;31mError: %s\033[0m\n' "$*" >&2; exit 1; }

case "$arch" in
    arm64 | x86_64) ;;
    *) die "This Mac's architecture, $arch, isn't one AniCal builds for" ;;
esac

root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"
work="build/macos-$arch"
dist="dist/macos-$arch"
version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' anical/__init__.py)"
[ -n "$version" ] || die "Couldn't read __version__ from anical/__init__.py"

if [ "$arch" = arm64 ]; then
    brew=/opt/homebrew/bin/brew
    [ -x "$brew" ] || die "Homebrew isn't installed at $brew. Install it from https://brew.sh"
    eval "$("$brew" shellenv)"  # its rsvg-convert and python first on PATH

    say "GTK stack from Homebrew"
    formulae=(gtk4 libadwaita pygobject3 adwaita-icon-theme librsvg)
    missing=()
    for formula in "${formulae[@]}"; do
        brew list --versions "$formula" >/dev/null || missing+=("$formula")
    done
    if [ ${#missing[@]} -gt 0 ]; then
        brew install "${missing[@]}"
    else
        echo "Already installed: ${formulae[*]}"
    fi
    pythons=("$(brew --prefix)"/opt/python@3.*/bin/python3.[0-9]*)
    reinstall="brew reinstall pygobject3"
else
    [ -x /opt/local/bin/port ] || die "MacPorts isn't installed. Install it from https://www.macports.org/install.php"
    export PATH="/opt/local/bin:/opt/local/sbin:$PATH"  # its rsvg-convert and python first

    say "GTK stack from MacPorts"
    # gtk4 defaults to X11 (needing XQuartz); +quartz compiles it from source with
    # the native backend. The rest are MacPorts' binaries.
    if [[ "$(port -q installed gtk4)" != *+quartz* ]]; then
        sudo port -N install gtk4 +quartz -x11
    fi
    ports=(libadwaita py313-gobject3 adwaita-icon-theme librsvg)
    missing=()
    for name in "${ports[@]}"; do
        [ -n "$(port -q installed "$name")" ] || missing+=("$name")
    done
    if [ ${#missing[@]} -gt 0 ]; then
        sudo port -N install "${missing[@]}"
    else
        echo "Already installed: gtk4 +quartz ${ports[*]}"
    fi
    pythons=(/opt/local/bin/python3.13)  # the one py313-gobject3 is built for
    reinstall="sudo port -n upgrade --force py313-gobject3"
fi

say "Python environment ($work/venv)"
python=""
for candidate in "${pythons[@]}"; do
    if [ -x "$candidate" ] && "$candidate" -c "import gi" 2>/dev/null; then python="$candidate"; fi
done
[ -n "$python" ] || die "No Python from the package manager can import gi. Try: $reinstall"
if [ ! -x "$work/venv/bin/python" ] || ! "$work/venv/bin/python" -c "import gi" 2>/dev/null; then
    rm -rf "$work/venv"
    "$python" -m venv --system-site-packages "$work/venv"
fi
# Installing "." builds in build/lib; stale files there would end up in the venv.
rm -rf build/lib build/bdist.* ./*.egg-info
"$work/venv/bin/pip" install --quiet --upgrade pip pyinstaller tzdata .

say "Icon"
packaging/macos/make-icns.sh "$work/AniCal.icns"

say "Freezing AniCal $version for $arch"
ANICAL_ICNS="$root/$work/AniCal.icns" "$work/venv/bin/pyinstaller" --noconfirm --log-level WARN \
    --distpath "$dist" --workpath "$work/pyinstaller" packaging/pyinstaller/anical.spec
codesign --force --deep --sign - "$dist/AniCal.app"
codesign --verify --verbose "$dist/AniCal.app"

say "Disk image"
dmg="out/AniCal-$version-macos-$arch.dmg"
mkdir -p out
rm -rf "$work/dmg" "$dmg"
mkdir -p "$work/dmg"
ditto "$dist/AniCal.app" "$work/dmg/AniCal.app"
ln -s /Applications "$work/dmg/Applications"
hdiutil create -volname AniCal -srcfolder "$work/dmg" -ov -format UDZO "$dmg"

if [ "$selftest" = 1 ]; then
    # A moved copy, as after installing. The package manager stays in place here (CI hides it),
    # so a missing library could go unnoticed; the CI self-test catches that.
    say "Self-test (a window opens for a few seconds)"
    rm -rf "$work/selftest"
    mkdir -p "$work/selftest"
    ditto "$dist/AniCal.app" "$work/selftest/AniCal.app"
    app="$work/selftest/AniCal.app/Contents/MacOS/AniCal"
    "$work/venv/bin/python" packaging/ci/run_selftest.py "out/macos-$arch-selftest" -- "$app"
    if [ "$screenshots" = 1 ]; then
        say "Setup wizard and Preferences screenshots"
        for step in 1 2 3 4; do
            ANICAL_SELFTEST_WIZARD=$step "$work/venv/bin/python" packaging/ci/run_selftest.py \
                "out/macos-$arch-wizard-$step" -- "$app" || echo "Step $step's self-test failed; carrying on."
        done
        ANICAL_SELFTEST_DIALOG=preferences "$work/venv/bin/python" packaging/ci/run_selftest.py \
            "out/macos-$arch-preferences" -- "$app" || echo "The Preferences self-test failed."
    fi
fi

say "Done"
echo "App:        $dist/AniCal.app"
echo "Disk image: $dmg"
[ "$selftest" = 1 ] && echo "Self-test:  out/macos-$arch-selftest/"
exit 0
