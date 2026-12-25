#!/bin/sh
# Install Linux Doctor as the 'ldoc' command.
#   ./install.sh            for your user only (~/.local/bin/ldoc)
#   sudo ./install.sh --system   for everyone (/usr/local/bin/ldoc)
#   ./install.sh --uninstall     remove it again (add sudo and --system for the system copy)
set -eu
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1 && ! command -v python2 >/dev/null 2>&1 && ! command -v python >/dev/null 2>&1 && [ ! -x /usr/libexec/platform-python ]; then
    echo "Linux Doctor needs Python (python3, or python2 on old systems). Install it first:"
    echo "  Debian/Ubuntu: sudo apt install python3     Red Hat/Fedora: sudo dnf install python3"
    echo "  Arch: sudo pacman -S python                 openSUSE: sudo zypper install python3"
    exit 1
fi

target="$HOME/.local/bin"
uninstall=0
for arg in "$@"; do
    case "$arg" in
        --system) target="/usr/local/bin" ;;
        --uninstall) uninstall=1 ;;
        *) echo "unknown option: $arg"; exit 2 ;;
    esac
done

if [ "$uninstall" = 1 ]; then
    rm -f "$target/ldoc" && echo "Removed $target/ldoc"
    exit 0
fi

[ -f dist/ldoc ] || sh tools/build.sh
mkdir -p "$target"
install -m 755 dist/ldoc "$target/ldoc"
echo "Installed $target/ldoc"

case ":$PATH:" in
    *":$target:"*) ;;
    *) echo "Note: $target is not in your PATH. Add this line to ~/.bashrc, then open a new terminal:"
       echo "  export PATH=\"$target:\$PATH\"" ;;
esac
echo "Try: ldoc check   or   ldoc \"disk is full\""
