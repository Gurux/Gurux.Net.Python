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

"""Example using a synchronous transaction and asynchronous notifications."""

import time
import locale
from gurux_common.receive_parameters import ReceiveParameters
from gurux_common.media_listener import IGXMediaListener
from gurux_common.enums import TraceLevel
from gurux_net._localization import gettext as _
from gurux_net import GXNet, IGXServerListener
from gurux_net.enums import NetworkType


# ---------------------------------------------------------------------------
# This example sends data to the server and waits reply.
# ---------------------------------------------------------------------------
# pylint: disable=no-self-argument, missing-class-docstring
class SampleClient(IGXMediaListener, IGXServerListener):
    """Print transport notifications during a request/reply exchange."""

    def __init__(self) -> None:
        """Configure the example endpoint and exchange sample messages."""
        # Define End Of Packet char.
        eop = "\n"
        # Make connection using TCP/IP to localhost.
        # Use ::1 if you want to use IP v6 address.
        media = GXNet(NetworkType.TCP, "localhost", 0)
        # Start to listen events from the media.
        media.add_listener(self)
        print(str(media))
        # Update port here to call on_property_changed event.
        media.port = 4061
        # Show all traces.
        media.trace = TraceLevel.VERBOSE
        # Set EOP for the media.
        media.eop = eop
        while True:
            try:
                # Open the connection.
                media.open()
                r = ReceiveParameters()
                r.eop = eop
                r.count = 5
                # Wait reply for 2 seconds.
                r.wait_time = 2000
                ############################
                # Send data synchronously.
                with media.begin_synchronous():
                    media.send("Hello world!")
                    # Send EOP
                    media.send(eop)
                    ret = media.receive(r)
                    if ret:
                        print(str(r.reply))
                    else:
                        raise TimeoutError(
                            _("Failed to receive reply from the server.")
                        )
                ############################
                # Send async data.
                media.send("Server !")
                media.send(eop)
                # Wait 1 second to receive reply from the server.
                time.sleep(1)
            except (OSError, ValueError, RuntimeError) as error:
                print(error)
            except KeyboardInterrupt:
                break
            finally:
                media.close()
        media.remove_listener(self)

    def on_error(self, sender, error):
        """
        Represents the method that will handle the error event of a Gurux
        component.

        sender :  The source of the event.
        error : An Exception object that contains the event data.
        """
        print(error)

    def on_received(self, sender, event):
        """Media component sends received data through this method.

        sender : The source of the event.
        event : Event arguments.
        """
        print(event)

    def on_media_state_change(self, sender, event):
        """Media component sends notification, when its state changes.
        sender : The source of the event.
        event : Event arguments.
        """
        print(event)

    def on_trace(self, sender, event):
        """Called when the Media is sending or receiving data.

        sender : The source of the event.
        event : Event arguments.
        """
        print(event)

    def on_property_changed(self, sender, event):
        """
        Event is raised when a property is changed on a component.

        sender : The source of the event.
        event : Event arguments.
        """
        print(event)

    def on_client_connected(self, sender, event):
        """Media component sends notification,
        when client connects to the server component.
        sender : The source of the event.
        event : Event arguments.
        """
        print(event)

    def on_client_disconnected(self, sender, event):
        """Media component sends notification,
        when client closes the connection to the server component.
        sender : The source of the event.
        event : Event arguments.
        """
        print(event)


if __name__ == "__main__":
    # Localize GXNet
    GXNet.localize(locale.getlocale()[0])
    SampleClient()
