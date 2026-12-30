#!/bin/sh
# Builds the Windows program on Linux with mingw-w64.  usage: build_windows.sh GEARSYSTEM_FOLDER SDL3_FOLDER OUT_FOLDER
#   GEARSYSTEM_FOLDER: Gearsystem at the commit in README.md, with gearsystem.patch applied
#   SDL3_FOLDER:       x86_64-w64-mingw32 from SDL3-devel-3.4.22-mingw.tar.gz
# The same compiler and sources give the same file, byte for byte, in any folder.
set -e
export LC_ALL=C SOURCE_DATE_EPOCH=1798588800
G=$(realpath "$1"); S=$(realpath "$2"); mkdir -p "$3/obj"; O=$(realpath "$3")
cd "$G/platforms/windows"
D=../shared/dependencies
export CPP="-DNDEBUG -DUNICODE -D_UNICODE -DWIN32_LEAN_AND_MEAN -DNOMINMAX -D_WIN32_WINNT=0x0A00 -DEMULATOR_BUILD=\\\"GGEDXDP-1\\\" -I../../src -I../shared/desktop -I$D/glad -I$D/imgui -I$D/json -I$D/mINI -I$D/miniz -I$D/stb -I$S/include"
export O G S
printf 'include ../shared/makefiles/Makefile.sources\nall:\n\t@printf "%%s\\n" $(SOURCES_C) $(SOURCES_CXX)\n' | make -s -f - all > "$O/list"
xargs -P "$(nproc)" -I{} sh -ec '
  f={}; o="$O/obj/$(basename "$f" | sed "s/\.[^.]*$//").o"; [ "$o" -nt "$f" ] && exit 0
  case $f in *.c) c="x86_64-w64-mingw32-gcc-posix -std=gnu99";; *) c="x86_64-w64-mingw32-g++-posix -std=gnu++11 -fno-exceptions -fno-rtti";; esac
  eval "$c -O2 -w -ffile-prefix-map=\"$G\"=gearsystem -ffile-prefix-map=\"$S\"=sdl $CPP -c -o \"$o\" \"$f\""' < "$O/list"
printf '1 ICON "iconfile.ico"\n1 24 "Gearsystem.manifest"\n' > "$O/icon.rc"
x86_64-w64-mingw32-windres -I. "$O/icon.rc" -O coff -o "$O/obj/icon.res.o"
x86_64-w64-mingw32-g++-posix -O2 -s -static -mwindows -municode -Wl,--no-insert-timestamp -o "$O/gearsystem-everdrive.exe" "$O"/obj/*.o "$S/lib/libSDL3.dll.a" \
  -lopengl32 -lgdi32 -lshell32 -lole32 -lcomdlg32 -lws2_32 -lwinmm -limm32 -lversion -luuid -ldwmapi
cp "$S/bin/SDL3.dll" "$O/"
cd "$O"; sha256sum gearsystem-everdrive.exe SDL3.dll
