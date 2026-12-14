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

"""Received payload with socket metadata."""

from typing import Any
from gurux_common.receive_event_args import ReceiveEventArgs
from gurux_common._compat import legacy_keywords


class _NetReceiveEventArgs(ReceiveEventArgs):  # pylint: disable=too-few-public-methods
    """Retain the source socket for applications replying to an event."""

    def __init__(
        self,
        data: Any = None,
        sender_information: Any = None,
        socket: Any = None,
        **kwargs: Any,
    ) -> None:
        """Associate received bytes with their peer and socket."""
        super().__init__(
            data,
            legacy_keywords(kwargs, {"senderInfo": "sender_information"}).get(
                "sender_information", sender_information
            ),
        )
        self.socket = socket
