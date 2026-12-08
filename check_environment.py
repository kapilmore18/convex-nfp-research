"""Used by Windows launchers before any package installation."""
import platform
import struct
import sys
import sysconfig

if not (3,10) <= sys.version_info[:2] <= (3,14):
    raise SystemExit('Use ordinary 64-bit CPython 3.10–3.14 (3.12 or 3.13 is suitable).')
if struct.calcsize('P') != 8:
    raise SystemExit('Use 64-bit Python; the Clipper2 wheel is not a 32-bit build.')
if sys.platform == 'win32' and platform.machine().lower() not in ('amd64','x86_64'):
    raise SystemExit('This launcher targets Windows x86-64. A matching Clipper2 ARM wheel is not included.')
if sys.platform == 'win32' and sysconfig.get_platform() != 'win-amd64':
    raise SystemExit('Use ordinary Windows Python from python.org, not an MSYS2/MinGW Python build.')
print('Python:',sys.version.split()[0],platform.machine())
