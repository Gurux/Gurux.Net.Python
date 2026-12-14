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

"""TCP server connection callbacks."""

from abc import abstractmethod
from typing import Any
from gurux_common._compat import CompatibleABC, method_alias


_LEGACY_METHODS = {
    "onClientConnected": "on_client_connected",
    "onClientDisconnected": "on_client_disconnected",
}


class IGXServerListener(CompatibleABC):
    """Observe connections and disconnects on the server worker threads."""

    _legacy_methods = _LEGACY_METHODS

    @abstractmethod
    def on_client_connected(self, sender: Any, event: Any) -> None:
        """Handle a newly accepted peer. Use sender.attach(event) for private I/O."""

    @abstractmethod
    def on_client_disconnected(self, sender: Any, event: Any) -> None:
        """Handle removal of the peer identified by event.sender_information."""


for _old, _new in _LEGACY_METHODS.items():
    setattr(IGXServerListener, _old, method_alias(_old, _new))
