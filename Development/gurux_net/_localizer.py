# --------------------------------------------------------------------------
# Gurux Ltd
#
# Copyright (c) Gurux Ltd.
#
# This file is part of Gurux Device Framework.
#
# Commit: $Format:%H$
# Date:   $Format:%cI$
#
# This software is available under either of the following licenses:
#
# 1. GNU General Public License, version 2 only (GPL-2.0-only).
#    See the LICENSE file included with this distribution.
#
# 2. A commercial license granted by Gurux Ltd under a separate written
#    agreement. Use under this option requires a valid commercial license
#    and is governed by the terms of that agreement.
#
# If you have not obtained a commercial license from Gurux Ltd,
# use of this software is governed by GPL-2.0-only.
#
# Commercial licensing: https://www.gurux.fi/
#
# SPDX-License-Identifier: GPL-2.0-only OR LicenseRef-Gurux-Commercial
# --------------------------------------------------------------------------

"""Select network translations without changing process-global gettext."""

import gettext as _gettext
from pathlib import Path
from typing import Any


class _GXLocalizer:
    """Maintain the network domain and optional explicit language."""

    _path = str(Path(__file__).with_name("locale"))
    _catalog = _gettext.translation("gurux_net", _path, fallback=True)

    @classmethod
    def gettext(cls, value: str) -> str:
        """Translate a message, falling back to the source string."""
        return cls._catalog.gettext(value)

    @classmethod
    def init(cls, lang_code: Any) -> None:
        """Use a language string, locale tuple or environment default."""
        if isinstance(lang_code, (list, tuple)):
            lang_code = lang_code[0] if lang_code else None
        languages = [lang_code] if lang_code else None
        cls._catalog = _gettext.translation(
            "gurux_net", cls._path, languages=languages, fallback=True
        )
