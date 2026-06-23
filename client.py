"""
A tiny redis-cli-style client. Connects to the MiniRedis server and lets
you type commands interactively.

Usage:
    python client.py
"""

import socket

HOST = "127.0.0.1"
PORT = 6380


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        banner = s.recv(1024).decode("utf-8")
        print(banner.strip())

        while True:
            try:
                line = input("minredis> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not line.strip():
                continue
            s.sendall((line + "\n").encode("utf-8"))
            if line.strip().upper() == "QUIT":
                print(s.recv(1024).decode("utf-8").strip())
                break
            response = s.recv(4096).decode("utf-8")
            print(response.strip())


if __name__ == "__main__":
    main()
