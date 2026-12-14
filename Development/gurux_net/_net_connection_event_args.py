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

"""Peer information for TCP server events."""

from typing import Any
from gurux_common.connection_event_args import ConnectionEventArgs
from gurux_common._compat import property_alias, legacy_keywords


class _GXNetConnectionEventArgs(ConnectionEventArgs):
    """Expose the peer endpoint and its socket to server listeners."""

    def __init__(
        self, sender_information: str = "", socket: Any = None, **kwargs: Any
    ) -> None:
        """Capture a peer name and socket without transferring ownership."""
        super().__init__(
            legacy_keywords(kwargs, {"senderInfo": "sender_information"}).get(
                "sender_information", sender_information
            )
        )
        self.socket = socket

    @property
    def sender_information(self) -> str:
        """Expose the common connection information under the Python event name."""
        return self.info or ""

    @sender_information.setter
    def sender_information(self, value: str) -> None:
        """Keep both endpoint names synchronized."""
        self.info = value

    senderInformation = property_alias("senderInformation", "sender_information")

    def __str__(self) -> str:
        """Return the peer address accepted by send and attach."""
        return self.sender_information
