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

"""Threaded TCP and UDP transport with isolated per-client framing."""

import socket
import select
import threading
from functools import partial
from typing import Any, Optional, List, Union

from gurux_common.validation_error import GXValidationError
from gurux_common.media_base import GXMediaBase
from gurux_common.synchronous_media_base import GXSynchronousMediaBase
from gurux_common.receive_parameters import ReceiveParameters
from gurux_common._compat import renamed_keywords, property_alias
from gurux_common.enums import MediaState
from ._localization import gettext as _
from .enums import NetworkType
from ._localizer import _GXLocalizer
from ._net_connection_event_args import _GXNetConnectionEventArgs
from ._net_receive_event_args import _NetReceiveEventArgs


def _address(peer: tuple) -> str:
    """Format an IPv4 or bracketed IPv6 endpoint for replies."""
    host, port = peer[:2]
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


class GXNet(GXMediaBase):  # pylint: disable=too-many-instance-attributes
    """TCP or UDP client/server. TCP servers attach per-peer request/reply sessions."""

    @renamed_keywords(networkType="network_type", portNo="port_no")
    def __init__(
        self,
        network_type: NetworkType = NetworkType.TCP,
        name: Optional[Union[str, int]] = None,
        port_no: int = 0,
    ) -> None:
        """Configure protocol, host and port. A numeric second argument creates a server."""
        super().__init__()
        self._protocol = network_type
        self.server = isinstance(name, int)
        self._host_name = None if isinstance(name, int) else name
        self._port = name if isinstance(name, int) else port_no
        self.use_ipv6 = False
        self.wait_time = 60000
        self.max_client_count = 0
        self.listen_backlog = 128
        self.enable_tcp_keep_alive = True
        self.tcp_keep_alive_idle_seconds = 60
        self.tcp_keep_alive_interval_seconds = 10
        self.tcp_keep_alive_retry_count = 3
        self._socket = None
        self._clients = {}
        self._parent = None
        self._key = None
        self._attached = False
        self._worker = None
        self._guard = threading.RLock()
        self._writer = threading.Lock()

    @property
    def host_name(self) -> Optional[str]:
        """Remote hostname or optional local bind address."""
        return self._host_name

    @host_name.setter
    def host_name(self, value: Optional[str]) -> None:
        """Notify listeners when the configured hostname changes."""
        if value != self._host_name:
            self._host_name = value
            self._changed("hostName")

    hostName = property_alias("hostName", "host_name")
    useIPv6 = property_alias("useIPv6", "use_ipv6")

    @property
    def protocol(self) -> NetworkType:
        """Selected TCP or UDP protocol."""
        return self._protocol

    @protocol.setter
    def protocol(self, value: NetworkType) -> None:
        """Change protocol and notify subscribers."""
        if value != self._protocol:
            self._protocol = value
            self._changed("protocol")

    @property
    def port(self) -> int:
        """Remote or listening port number."""
        return self._port

    @port.setter
    def port(self, value: int) -> None:
        """Change port and notify subscribers."""
        if value != self._port:
            self._port = value
            self._changed("port")

    @staticmethod
    def localize(lang_code: str) -> None:
        """Select the network resource language for legacy display strings."""
        _GXLocalizer.init(lang_code)

    def get_validation_errors(self) -> List[GXValidationError]:
        """Collect endpoint and socket problems. Servers may request an ephemeral port."""
        errors = []
        if not 0 <= self.port <= 65535 or (not self.server and not self.port):
            errors.append(GXValidationError("Port", "OutOfRange", _("Invalid port.")))
        if not self.server and not (self.host_name or "").strip():
            errors.append(
                GXValidationError("HostName", "Required", _("Invalid host name."))
            )
        if not isinstance(self.protocol, NetworkType):
            errors.append(
                GXValidationError(
                    "Protocol", "InvalidValue", _("Invalid network protocol.")
                )
            )
        for field, value, minimum in (
            ("MaxClientCount", self.max_client_count, 0),
            ("ListenBacklog", self.listen_backlog, 0),
            ("WaitTime", self.wait_time, -1),
        ):
            if value < minimum:
                errors.append(
                    GXValidationError(field, "OutOfRange", _("Invalid network limits."))
                )
        for field, value in (
            ("TcpKeepAliveIdleSeconds", self.tcp_keep_alive_idle_seconds),
            ("TcpKeepAliveIntervalSeconds", self.tcp_keep_alive_interval_seconds),
            ("TcpKeepAliveRetryCount", self.tcp_keep_alive_retry_count),
        ):
            if value <= 0:
                errors.append(
                    GXValidationError(
                        field, "OutOfRange", _("Invalid TCP keepalive settings.")
                    )
                )
        return errors

    def get_name(self) -> str:
        """Return the configured host and port."""
        return f"{self.host_name or ''}:{self.port}"

    def get_media_type(self) -> str:
        """Return the settings identifier for network media."""
        return "Net"

    def __str__(self) -> str:
        """Format protocol, server role and endpoint for display."""
        role = _("Server") + " " if self.server else ""
        return f"{self.protocol.name} {role}{self.get_name()}"

    def is_open(self) -> bool:
        """Return whether this session owns a live socket."""
        return self._socket is not None

    def _configure(self, sock: socket.socket) -> None:
        """Apply TCP keepalive where the platform exposes the corresponding options."""
        sock.setsockopt(
            socket.SOL_SOCKET, socket.SO_KEEPALIVE, int(self.enable_tcp_keep_alive)
        )
        if self.enable_tcp_keep_alive:
            for option, value in (
                ("TCP_KEEPIDLE", self.tcp_keep_alive_idle_seconds),
                ("TCP_KEEPINTVL", self.tcp_keep_alive_interval_seconds),
                ("TCP_KEEPCNT", self.tcp_keep_alive_retry_count),
            ):
                if hasattr(socket, option):
                    sock.setsockopt(socket.IPPROTO_TCP, getattr(socket, option), value)

    def open(self) -> None:
        """Connect or bind, then start a receiver. Attached clients cannot reconnect."""
        if self._parent:
            raise RuntimeError(_("An attached client cannot reconnect."))
        self.close()
        self.validate()
        self._state(MediaState.OPENING)
        tcp = self.protocol == NetworkType.TCP
        family = (
            socket.AF_INET6
            if self.use_ipv6 or ":" in (self.host_name or "")
            else socket.AF_INET
        )
        sock = socket.socket(family, socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM)
        try:
            endpoint = (self.host_name or "", self.port)
            if self.server:
                sock.bind(endpoint)
                self._port = sock.getsockname()[1]
                if tcp:
                    sock.listen(self.listen_backlog)
            else:
                if tcp:
                    self._configure(sock)
                sock.settimeout(self.wait_time / 1000 if self.wait_time > 0 else None)
                sock.connect(endpoint)
            sock.settimeout(self.wait_time / 1000 if self.wait_time > 0 else None)
            self._start_session(datagrams=not tcp)
            self._socket = sock
            self._state(MediaState.OPEN)
            if self._socket is sock:
                self._start_worker(
                    sock, self._accept if self.server and tcp else self._read
                )
        except BaseException:
            sock.close()
            self._socket = None
            self._buffer.close()
            self._state(MediaState.CLOSED)
            raise

    def _start_worker(self, sock: socket.socket, target: Any) -> None:
        """Start one worker bound to a specific socket generation."""
        self._worker = threading.Thread(
            target=self._run, args=(sock, target), daemon=True
        )
        self._worker.start()

    # Parent and child sockets are both GXNet instances. They share session
    # state, counters and callbacks without exposing those internals publicly.
    # pylint: disable=protected-access
    def _run(self, sock: socket.socket, target: Any) -> None:
        """Dispatch incoming data until shutdown, EOF or transport failure."""
        try:
            while self._socket is sock:
                try:
                    if not select.select([sock], [], [], 0.25)[0]:
                        continue
                    if not target(sock):
                        break
                except socket.timeout:
                    continue
        # Relay worker failures to the waiting caller before closing the session.
        except Exception as error:  # pylint: disable=broad-exception-caught
            if self._socket is sock:
                self._buffer.set_exception(error)
                (self._parent if self._parent and not self._attached else self)._error(
                    error
                )
        finally:
            if self._socket is sock:
                self.close()

    def _accept(self, sock: socket.socket) -> bool:
        """Accept one client, enforcing capacity before publishing the connection."""
        conn, peer = sock.accept()
        key = _address(peer)
        try:
            conn.settimeout(self.wait_time / 1000 if self.wait_time > 0 else None)
            self._configure(conn)
            child = GXNet(NetworkType.TCP, *peer[:2])
            child._parent = self
            child._key = key
            child._start_session()
            child._socket = conn
            with self._guard:
                if self._socket is not sock or (
                    self.max_client_count
                    and len(self._clients) >= self.max_client_count
                ):
                    conn.close()
                    return True
                self._clients[key] = child
            event = _GXNetConnectionEventArgs(key, conn)
            notified = self._emit("on_client_connected", event)
            if not notified or not event.accept:
                child.close()
                return True
            if child._socket is conn:
                child._start_worker(conn, child._read)
        # Isolate failures on a single peer so the listener keeps accepting clients.
        except Exception as error:  # pylint: disable=broad-exception-caught
            conn.close()
            self.disconnect_client(key)
            self._error(error)
        return True

    def _read(self, sock: socket.socket) -> bool:
        """Read a chunk or datagram and route it to the correct peer buffer."""
        udp = self.protocol == NetworkType.UDP
        if udp:
            data, peer = sock.recvfrom(65536)
        else:
            data = sock.recv(65536)
            if not data:
                return False
            peer = sock.getpeername()
        if self._socket is not sock:
            return False
        owner = self
        if self._parent:
            if self._attached:
                with self._parent._counter_lock:
                    self._parent._received += len(data)
            else:
                owner = self._parent
        packets = GXSynchronousMediaBase() if udp else self._packets
        owner._publish(
            data, _address(peer), packets, partial(_NetReceiveEventArgs, socket=sock)
        )
        return True

    def get_active_clients(self) -> List[str]:
        """Return a snapshot of connected TCP peer addresses."""
        with self._guard:
            return list(self._clients)

    def disconnect_client(self, address: str) -> None:
        """Close the indicated peer if it is still connected."""
        child = self._clients.get(address)
        if child:
            child.close()

    def attach(self, info: Any) -> "GXNet":
        """Return the peer media for an address or event, redirecting subsequent data."""
        key = getattr(info, "sender_information", getattr(info, "info", info))
        with self._guard:
            child = self._clients.get(key)
            if not child:
                raise ValueError(_("Client is not connected."))
            if not child._attached:
                child.eop = self.eop
                child.trace = self.trace
                child._attached = True
            return child

    def send(self, data: Any, receiver: Any = None) -> None:
        """Write bytes to a connected socket or server peer address/event."""
        sock = self._socket
        if not sock:
            raise ValueError(_("Invalid connection."))
        payload = self.get_bytes(data)
        key = getattr(receiver, "sender_information", receiver)
        if self.server and not key:
            raise ValueError(_("A destination address is required."))
        if self.server and self.protocol == NetworkType.TCP:
            child = self._clients.get(key)
            if not child:
                raise ValueError(_("Client is not connected."))
            child.send(payload)
            return
        with self._writer:
            if self.server:
                host, port = key.rsplit(":", 1)
                sock.sendto(payload, (host.strip("[]"), int(port)))
            else:
                sock.sendall(payload)
        self._sent_data(payload)
        if self._parent:
            self._parent._sent_data(payload)

    # pylint: enable=protected-access

    def _check_receiver(self) -> None:
        """Require a single peer for TCP request/reply reads."""
        if self.server and self.protocol == NetworkType.TCP:
            raise RuntimeError(_("Attach a TCP client before receiving."))

    def receive(self, args: ReceiveParameters) -> bool:
        """Wait for a reply on a client, attached TCP peer or UDP socket."""
        self._check_receiver()
        return super().receive(args)

    async def receive_async(self, args: ReceiveParameters) -> bool:
        """Await a peer reply without blocking the event loop."""
        self._check_receiver()
        return await super().receive_async(args)

    def close(self) -> None:
        """Stop the socket and its clients, waking readers without joining the caller."""
        with self._guard:
            sock = self._socket
            if not sock:
                return
            self._socket = None
            worker, self._worker = self._worker, None
            clients = list(self._clients.values())
            if worker is threading.current_thread():
                self._buffer.finish()
            else:
                self._buffer.close()
        try:
            self._state(MediaState.CLOSING)
        finally:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
            for client in clients:
                client.close()
            if worker and worker is not threading.current_thread():
                worker.join(timeout=1)
            if self._parent:
                # Unregister this peer under the parent GXNet lock.
                # pylint: disable=protected-access
                parent = self._parent
                with parent._guard:
                    if parent._clients.get(self._key) is self:
                        del parent._clients[self._key]
                parent._emit(
                    "on_client_disconnected", _GXNetConnectionEventArgs(self._key, sock)
                )
            self._state(MediaState.CLOSED)

    def _settings_dict(self, xml: bool) -> dict:
        """Use IP and IPv6 in XML and the full property names in JSON."""
        return {
            "IP" if xml else "HostName": self.host_name or "",
            "Port": self.port,
            "Protocol": self.protocol.value,
            "Server": int(self.server) if xml else self.server,
            "IPv6" if xml else "UseIPv6": int(self.use_ipv6) if xml else self.use_ipv6,
            "MaxClientCount": self.max_client_count,
            "WaitTime": self.wait_time,
            "EnableTcpKeepAlive": (
                str(self.enable_tcp_keep_alive).lower()
                if xml
                else self.enable_tcp_keep_alive
            ),
            "TcpKeepAliveIdleSeconds": self.tcp_keep_alive_idle_seconds,
            "TcpKeepAliveIntervalSeconds": self.tcp_keep_alive_interval_seconds,
            "TcpKeepAliveRetryCount": self.tcp_keep_alive_retry_count,
        }

    def _apply_settings(self, fields: dict) -> None:
        """Parse all fields before changing a closed endpoint."""
        if self.is_open():
            raise RuntimeError(_("Close the media before changing settings."))
        protocol = str(fields.get("Protocol", 1))
        values = {
            "_host_name": fields.get("IP", fields.get("HostName", "")),
            "_port": int(fields.get("Port", 0)),
            "_protocol": (
                NetworkType(int(protocol))
                if protocol.isdigit()
                else NetworkType[protocol.upper()]
            ),
            "server": self._boolean(fields.get("Server", False)),
            "use_ipv6": self._boolean(fields.get("IPv6", fields.get("UseIPv6", False))),
            "max_client_count": int(fields.get("MaxClientCount", 0)),
            "wait_time": int(fields.get("WaitTime", 60000)),
            "enable_tcp_keep_alive": self._boolean(fields.get("EnableTcpKeepAlive", True)),
            "tcp_keep_alive_idle_seconds": int(fields.get("TcpKeepAliveIdleSeconds", 60)),
            "tcp_keep_alive_interval_seconds": int(
                fields.get("TcpKeepAliveIntervalSeconds", 10)
            ),
            "tcp_keep_alive_retry_count": int(fields.get("TcpKeepAliveRetryCount", 3)),
        }
        vars(self).update(values)
