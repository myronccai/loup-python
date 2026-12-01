# lanes: native
# asyncio's event loop on kqueue: tasks, timeouts, streams over a loopback
# server, subprocesses, queues and task groups.
import asyncio


async def worker(name, delay, out):
    await asyncio.sleep(delay)
    out.append(name)
    return name.upper()


async def handle(reader, writer):
    data = await reader.readline()
    writer.write(b"echo: " + data)
    await writer.drain()
    writer.close()
    await writer.wait_closed()


async def ticker(n):
    for i in range(n):
        yield i
        await asyncio.sleep(0)


async def main():
    out = []
    results = await asyncio.gather(worker("b", 0.02, out), worker("a", 0.01, out), worker("c", 0.03, out))
    print(results, out)
    try:
        await asyncio.wait_for(asyncio.sleep(1), timeout=0.05)
    except TimeoutError:
        print("wait_for timed out")
    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(b"ping\n")
    await writer.drain()
    print(await reader.readline())
    writer.close()
    await writer.wait_closed()
    server.close()
    await server.wait_closed()
    proc = await asyncio.create_subprocess_exec("echo", "from a subprocess", stdout=asyncio.subprocess.PIPE)
    stdout, _ = await proc.communicate()
    print(stdout, proc.returncode)
    proc = await asyncio.create_subprocess_shell("exit 3")
    print("shell", await proc.wait())
    queue = asyncio.Queue()

    async def producer():
        for i in range(3):
            await queue.put(i)
        await queue.put(None)

    async def consumer():
        got = []
        while (item := await queue.get()) is not None:
            got.append(item)
        return got

    print(await asyncio.gather(producer(), consumer()))
    async with asyncio.TaskGroup() as group:
        task = group.create_task(worker("x", 0, []))
    print(task.result())
    print([i async for i in ticker(3)])
    event = asyncio.Event()
    asyncio.get_running_loop().call_later(0.01, event.set)
    await event.wait()
    print("event set", event.is_set())


asyncio.run(main())
