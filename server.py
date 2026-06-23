"""
A minimal TCP server exposing MiniRedis over a line-based text protocol,
so it can be driven with `nc localhost 6380` or the included client.py,
the same way real Redis is driven with redis-cli.

One thread per connection. Fine for a portfolio project; a production
version would use asyncio or an event loop instead.
"""

import socket
import threading

from store import MiniRedis
from commands import dispatch

HOST = "127.0.0.1"
PORT = 6380


def handle_client(conn: socket.socket, addr, store: MiniRedis):
    print(f"[+] Client connected: {addr}")
    with conn:
        conn.sendall(b"MiniRedis ready. Type commands, or QUIT to disconnect.\r\n")
        buffer = b""
        while True:
            try:
                data = conn.recv(1024)
            except ConnectionError:
                break
            if not data:
                break
            buffer += data
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                text = line.decode("utf-8", errors="replace").strip()
                if not text:
                    continue
                if text.upper() == "QUIT":
                    conn.sendall(b"Bye\r\n")
                    return
                response = dispatch(store, text)
                conn.sendall((response + "\r\n").encode("utf-8"))
    print(f"[-] Client disconnected: {addr}")


def main():
    store = MiniRedis(max_keys=1000, sweep_interval=1.0)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print(f"MiniRedis server listening on {HOST}:{PORT}")

    try:
        while True:
            conn, addr = server.accept()
            t = threading.Thread(target=handle_client, args=(conn, addr, store), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        store.close()
        server.close()


if __name__ == "__main__":
    main()
