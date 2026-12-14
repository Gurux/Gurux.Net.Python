See An [Gurux](http://www.gurux.org/ "Gurux") for an overview.

Join the Gurux Community or follow [@Gurux](https://twitter.com/guruxorg "@Gurux") for project updates.

With gurux.net component you can send data easily syncronously or asyncronously using TCP or UDP connection.

Open Source GXNet media component, made by Gurux Ltd, is a part of GXMedias set of media components, which programming interfaces help you implement communication by chosen connection type. Gurux media components also support the following connection types: serial port.

For more info check out [Gurux](http://www.gurux.org/ "Gurux").

We are updating documentation on Gurux web page. 

If you have problems you can ask your questions in Gurux [Forum](http://www.gurux.org/forum).

## Request and reply

Use Python 3.8 or later and the matching gurux-common development package.
The following example expects an endpoint that replies with a newline.

    from gurux_common import ReceiveParameters
    from gurux_net import GXNet

    media = GXNet(name="localhost", port_no=4061)
    args = ReceiveParameters()
    args.wait_time = 2000
    args.eop = b"\n"
    with media, media.begin_synchronous():
        media.send(b"hello\n")
        if media.receive(args):
            print(args.reply)

For asyncio, reserve the entire exchange before sending.

    async def exchange(media, payload):
        args = ReceiveParameters()
        args.wait_time = 2000
        args.eop = b"\n"
        async with media.as_async() as transport:
            async with transport.begin_synchronous():
                await transport.send(payload)
                if await transport.receive(args):
                    return args.reply

Receive cancellation releases the waiter immediately. Blocking open, send and
close run on worker threads and cancellation waits for the current I/O call.
Configure the endpoint before opening. Use settings for XML fragments or
json_settings for JSON. Listener callbacks run on transport threads.

For a TCP server, set server to True and use get_active_clients(),
attach(address) and disconnect_client(address). Port zero selects an
ephemeral listener port. UDP servers can reply with send(data, event).
Each synchronous or async UDP receive reads at most one datagram. If it
ends before the requested count or terminator, receive returns False and
appends the available bytes to reply. Clear reply before reading another
datagram. Use on_received for sender information.

## Migration

Legacy entry points delegate to the new API and emit DeprecationWarning.

| Previous name | Recommended name |
| --- | --- |
| addListener | add_listener |
| removeListener | remove_listener |
| getName | get_name |
| isOpen | is_open |
| getMediaType | get_media_type |
| getSettings | get_settings |
| setSettings | set_settings |
| getSynchronous | get_synchronous |
| getIsSynchronous | get_is_synchronous |
| resetSynchronousBuffer | reset_synchronous_buffer |
| getBytesSent | get_bytes_sent |
| getBytesReceived | get_bytes_received |
| resetByteCounters | reset_byte_counters |
| onError | on_error |
| onReceived | on_received |
| onMediaStateChange | on_media_state_change |
| onTrace | on_trace |
| onPropertyChanged | on_property_changed |
| waitTime | wait_time |
| GXNet.py, gx_net.py | net.py |
| IGXServerListener.py, igx_server_listener.py | server_listener.py |
| NetworkType.py | network_type.py |
| networkType | network_type |
| portNo | port_no |
| hostName | host_name |
| useIPv6 | use_ipv6 |
| onClientConnected | on_client_connected |
| onClientDisconnected | on_client_disconnected |
