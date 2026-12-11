"""Replace the bundled Linux toolchain when cargo-dist installs Imre."""

import sys
from pathlib import Path

installer = Path(sys.argv[1])
install = '''    for _bin_name in $_bins; do
        ensure mv "$_install_temp/$_bin_name" "$_install_dir"'''
# Validate the incoming tree before touching the installation. Keep the backup
# on the destination filesystem so a failed replacement can be rolled back.
replace_toolchain = '''    for _bin_name in $_bins; do
        [ "$_bin_name" = imre-toolchain ] || continue
        _incoming="$_install_temp/imre-toolchain"
        _current="$_install_dir/imre-toolchain"
        _previous="$_install_temp/previous-toolchain"
        if [ -L "$_incoming" ] || [ ! -s "$_incoming/licenses/sources.tsv" ] ||
           [ ! -x "$_incoming/bin/clang" ] || [ ! -x "$_incoming/bin/ld.lld" ] ||
           [ ! -s "$_incoming/link/Scrt1.o" ]; then
            err "incomplete imre-toolchain in the release archive"
        fi
        if [ -e "$_current" ] || [ -L "$_current" ]; then
            if [ -L "$_current" ] || [ ! -f "$_current/licenses/sources.tsv" ]; then
                err "refusing to replace an unrecognized $_current"
            fi
            ensure mv "$_current" "$_previous"
            if ! mv "$_incoming" "$_current"; then
                mv "$_previous" "$_current" || err "could not restore $_current from $_previous"
                err "could not install $_incoming. Restored $_current"
            fi
        else
            ensure mv "$_incoming" "$_current"
        fi
    done
    for _bin_name in $_bins; do
        [ "$_bin_name" = imre-toolchain ] && continue
        ensure mv "$_install_temp/$_bin_name" "$_install_dir"'''
text = installer.read_text()
if text.count(install) != 1:
    raise SystemExit("unexpected cargo-dist shell installation layout")
installer.write_text(text.replace(install, replace_toolchain))
