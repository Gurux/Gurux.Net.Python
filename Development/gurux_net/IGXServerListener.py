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

"""Deprecated import path. Use gurux_net.server_listener."""

from typing import Any, TYPE_CHECKING
from gurux_common._compat import obsolete
from .server_listener import IGXServerListener as _implementation

if TYPE_CHECKING:
    IGXServerListener = _implementation

__all__ = ["IGXServerListener"]


def __getattr__(name: str) -> Any:
    """Resolve the old export without creating a second class."""
    if name != "IGXServerListener":
        raise AttributeError(name)
    obsolete(__name__, "gurux_net.server_listener")
    return _implementation
