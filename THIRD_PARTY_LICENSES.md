# Third-party licences

## Source code

The CrossArm source code has **no runtime dependency**: the command line and
the converter use the Python standard library only. The desktop window uses
[pywebview](https://pywebview.flowrl.com/), an optional dependency
(`pip install crossarm[gui]`, Windows). Nothing in this repository is copied
from another project.

`pytest` and `ruff` (both MIT) are development tools. They are not distributed
with CrossArm.

## CrossArm.exe

The Windows executable is built with [PyInstaller](https://pyinstaller.org/),
which bundles a Python interpreter and the libraries the program imports. The
components below are therefore redistributed inside `CrossArm.exe`, and their
licences apply to that file.

| Component | Why it is there | Licence |
|---|---|---|
| CPython | the interpreter running CrossArm | PSF License Agreement |
| Tcl/Tk | used by `tkinter` for the image shown while the exe starts, and for the classic window | Tcl/Tk licence (BSD-style) |
| pywebview | shows the window's page | BSD 3-Clause |
| Microsoft.Web.WebView2 (three DLLs in pywebview) | connects the window to the WebView2 of Windows | BSD 3-Clause, Microsoft |
| pythonnet, clr_loader | used by pywebview to call Windows | MIT |
| cffi | used by clr_loader | MIT-0 |
| pycparser | used by cffi | BSD 3-Clause |
| bottle, proxy_tools | imported by pywebview; its web server is never started | MIT |
| typing_extensions | imported by pywebview | PSF License Agreement |
| zlib, libffi, OpenSSL and other CPython support libraries | shipped inside CPython | permissive, see the CPython licence |

The WebView2 Runtime itself is part of Windows: it is not in `CrossArm.exe`.

PyInstaller itself is GPL-2.0-or-later **with an exception that permits
building and distributing non-free programs**, including commercial ones. It
is a build tool and is not part of the distributed executable, so its terms do
not reach `CrossArm.exe`.

### CPython — PSF License Agreement

CPython is copyright © 2001-2026 Python Software Foundation; All Rights
Reserved. It is distributed under the PSF License Agreement, whose full text,
together with the licences of the third-party software bundled with CPython,
is reproduced in the `LICENSE.txt` file of the Python distribution and at
<https://docs.python.org/3/license.html>.

That file is shipped alongside `CrossArm.exe` in each release, as
`python_license.txt`.

### Tcl/Tk

```
This software is copyrighted by the Regents of the University of
California, Sun Microsystems, Inc., Scriptics Corporation, ActiveState
Corporation and other parties.  The following terms apply to all files
associated with the software unless explicitly disclaimed in
individual files.

The authors hereby grant permission to use, copy, modify, distribute,
and license this software and its documentation for any purpose, provided
that existing copyright notices are retained in all copies and that this
notice is included verbatim in any distributions. No written agreement,
license, or royalty fee is required for any of the authorized uses.
Modifications to this software may be copyrighted by their authors
and need not follow the licensing terms described here, provided that
the new terms are clearly indicated on the first page of each file where
they apply.

IN NO EVENT SHALL THE AUTHORS OR DISTRIBUTORS BE LIABLE TO ANY PARTY
FOR DIRECT, INDIRECT, SPECIAL, INCIDENTAL, OR CONSEQUENTIAL DAMAGES
ARISING OUT OF THE USE OF THIS SOFTWARE, ITS DOCUMENTATION, OR ANY
DERIVATIVES THEREOF, EVEN IF THE AUTHORS HAVE BEEN ADVISED OF THE
POSSIBILITY OF SUCH DAMAGE.

THE AUTHORS AND DISTRIBUTORS SPECIFICALLY DISCLAIM ANY WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE, AND NON-INFRINGEMENT.  THIS SOFTWARE
IS PROVIDED ON AN "AS IS" BASIS, AND THE AUTHORS AND DISTRIBUTORS HAVE
NO OBLIGATION TO PROVIDE MAINTENANCE, SUPPORT, UPDATES, ENHANCEMENTS, OR
MODIFICATIONS.

GOVERNMENT USE: If you are acquiring this software on behalf of the
U.S. government, the Government shall have only "Restricted Rights"
in the software and related documentation as defined in the Federal
Acquisition Regulations (FARs) in Clause 52.227.19 (c) (2).  If you
are acquiring the software on behalf of the Department of Defense, the
software shall be classified as "Commercial Computer Software" and the
Government shall have only "Restricted Rights" as defined in Clause
252.227-7014 (b) (3) of DFARs.  Notwithstanding the foregoing, the
authors grant the U.S. Government and others acting in its behalf
permission to use and distribute the software in accordance with the
terms specified in this license.
```

### BSD 3-Clause: pywebview, Microsoft.Web.WebView2, pycparser

pywebview: Copyright (c) 2014-2017, Roman Sirokov. All rights reserved.\
Microsoft.Web.WebView2: Copyright (C) Microsoft Corporation. All rights reserved.\
pycparser: Copyright (c) 2008-2027, Eli Bendersky. All rights reserved.

```
Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.
* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.
* Neither the name of the copyright holder nor the names of its contributors
  may be used to endorse or promote products derived from this software
  without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

### MIT: pythonnet, clr_loader, bottle, proxy_tools

pythonnet: Copyright (c) 2006-2021 the contributors of the Python.NET project\
clr_loader: Copyright (c) 2019-2026 Benedikt Reinartz\
bottle: Copyright (c) 2009-2024, Marcel Hellkamp\
proxy_tools: Jonathan Tushman

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

cffi (Armin Rigo, Maciej Fijalkowski and contributors) is under MIT-0: the
same text without the condition on the copyright notice.

These licences cover the bundled components only. CrossArm itself is licensed
under the [Business Source License 1.1](LICENSE).
