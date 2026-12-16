# Third-party notices — ACC Trigger Haptics v0.3.0

This package contains the following third-party components in
addition to the MIT-licensed ACC Trigger Haptics project code (see
`LICENSE` and `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt`):

- **Python 3.12.15** — Python Software Foundation License.
  Bundled as the embedded runtime (`python312.dll`, standard library).
  Full license text: `licenses/Python-3.12-LICENSE.txt`.
- **PySide6-Essentials 6.12.0 / shiboken6 6.12.0 / Qt 6.12.0**
  (`QtCore`, `QtGui`, `QtWidgets` and bundled Qt plugins).
  PySide6 is licensed under LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only.
  Qt is available under LGPL-3.0 / GPL / commercial terms. This release is
  distributed under the LGPL-3.0 terms; license texts are in
  `licenses/LGPL-3.0.txt` and `licenses/GPL-3.0.txt`.
  Qt commercial notice: `licenses/Qt-Commercial-Notice.txt`.
  Source and license information: https://www.qt.io/licensing and
  https://code.qt.io/cgit/pyside/pyside-setup.git/
- **PyInstaller 6.22.3** — GPL-2.0 with the PyInstaller bootloader exception.
  The bootloader and packaged runtime bootstrap are included in the EXE.
  Full license text: `licenses/PyInstaller-COPYING.txt`.

Build-time-only tools (PyInstaller hooks, pefile, altgraph, packaging,
pywin32-ctypes, setuptools) are not required at runtime beyond any code
already embedded in the frozen executable.
