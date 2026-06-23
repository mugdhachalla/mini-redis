"""
Command layer: parses a line of text into a command + args and dispatches
to the MiniRedis store. Kept separate from networking so it can be unit
tested without sockets, and reused by both the TCP server and a local CLI.
"""

from store import MiniRedis


class CommandError(Exception):
    pass


def dispatch(store: MiniRedis, line: str) -> str:
    """Parse a single command line and return the response string."""
    parts = line.strip().split()
    if not parts:
        return "(error) empty command"

    cmd = parts[0].upper()
    args = parts[1:]

    try:
        if cmd == "SET":
            return _cmd_set(store, args)
        elif cmd == "GET":
            return _cmd_get(store, args)
        elif cmd == "DEL":
            return _cmd_del(store, args)
        elif cmd == "EXISTS":
            return _cmd_exists(store, args)
        elif cmd == "EXPIRE":
            return _cmd_expire(store, args)
        elif cmd == "TTL":
            return _cmd_ttl(store, args)
        elif cmd == "KEYS":
            return _cmd_keys(store, args)
        elif cmd == "FLUSHALL":
            store.flush()
            return "OK"
        elif cmd == "STATS":
            return _cmd_stats(store)
        elif cmd == "PING":
            return "PONG"
        else:
            return f"(error) unknown command '{cmd}'"
    except CommandError as e:
        return f"(error) {e}"


def _cmd_set(store: MiniRedis, args: list[str]) -> str:
    # SET key value [EX seconds]
    if len(args) < 2:
        raise CommandError("SET requires key and value")
    key, value = args[0], args[1]
    ttl = None
    if len(args) >= 4 and args[2].upper() == "EX":
        try:
            ttl = float(args[3])
        except ValueError:
            raise CommandError("EX must be a number of seconds")
    store.set(key, value, ttl=ttl)
    return "OK"


def _cmd_get(store: MiniRedis, args: list[str]) -> str:
    if len(args) != 1:
        raise CommandError("GET requires exactly one key")
    value = store.get(args[0])
    return "(nil)" if value is None else str(value)


def _cmd_del(store: MiniRedis, args: list[str]) -> str:
    if not args:
        raise CommandError("DEL requires at least one key")
    count = sum(1 for k in args if store.delete(k))
    return str(count)


def _cmd_exists(store: MiniRedis, args: list[str]) -> str:
    if len(args) != 1:
        raise CommandError("EXISTS requires exactly one key")
    return "1" if store.exists(args[0]) else "0"


def _cmd_expire(store: MiniRedis, args: list[str]) -> str:
    if len(args) != 2:
        raise CommandError("EXPIRE requires key and seconds")
    key, seconds = args[0], args[1]
    try:
        seconds_f = float(seconds)
    except ValueError:
        raise CommandError("seconds must be a number")
    return "1" if store.expire(key, seconds_f) else "0"


def _cmd_ttl(store: MiniRedis, args: list[str]) -> str:
    if len(args) != 1:
        raise CommandError("TTL requires exactly one key")
    result = store.ttl(args[0])
    if result == -2:
        return "-2"
    if result == -1:
        return "-1"
    return f"{result:.2f}"


def _cmd_keys(store: MiniRedis, args: list[str]) -> str:
    keys = store.keys()
    return " ".join(keys) if keys else "(empty)"


def _cmd_stats(store: MiniRedis) -> str:
    stats = store.stats()
    return ", ".join(f"{k}={v}" for k, v in stats.items())
