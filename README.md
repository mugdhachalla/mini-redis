# MiniRedis

A small in-memory key-value store built from scratch in Python - a simplified version of Redis. Supports TTL-based key expiry, LRU eviction under memory pressure, and a real TCP server/client so it can be driven the same way you'd drive `redis-cli`.


## Why this exists

This project implements the actual data structures and systems concepts a real in-memory store relies on:

- **O(1) get/set with LRU eviction** — an `OrderedDict` with `move_to_end()` tracks recency without needing a hand-rolled doubly linked list.
- **TTL expiry, implemented two ways at once** (the same way Redis does it):
  - *Passive*: checked lazily whenever a key is read.
  - *Active*: a background sweeper thread purges expired keys on an interval, even if nobody ever reads them again.
- **Thread-safe core** via a single `RLock`, since the server handles one thread per client connection.
- **A real text-based network protocol over TCP** — the store isn't just a Python object, it's a service other programs can connect to and talk to.

## Project structure

```
mini-redis/
├── store.py          # Core data structure: TTL + LRU in-memory store
├── commands.py        # Parses text commands into store calls
├── server.py           # TCP server exposing the store, one thread per 
├── client.py             # Minimal CLI client (like redis-cli)
├── tests/
│   └── test_store.py    # Unit tests for the core store
├── .gitignore
└── README.md
````

## Supported commands

| Command | Example | Description |
|---|---|---|
| `SET` | `SET name mugdha` | Set a key. |
| `SET` with TTL | `SET session abc123 EX 30` | Expires automatically after 30 seconds. |
| `GET` | `GET name` | Returns the value, or `(nil)` if missing/expired. |
| `DEL` | `DEL name` | Deletes one or more keys, returns count deleted. |
| `EXISTS` | `EXISTS name` | Returns `1` or `0`. |
| `EXPIRE` | `EXPIRE name 60` | Attaches a TTL to an existing key. |
| `TTL` | `TTL name` | Seconds remaining; `-1` if no TTL set, `-2` if missing. |
| `KEYS` | `KEYS` | Lists all live (non-expired) keys. |
| `STATS` | `STATS` | Hits, misses, evictions, expirations. |
| `FLUSHALL` | `FLUSHALL` | Clears the whole store. |
| `PING` | `PING` | Returns `PONG`. |

## Getting started

**Requirements:** Python 3.10+ (uses `dict | None` type hints), no external dependencies.

**1. Clone and enter the project:**
```bash
git clone https://github.com/mugdhachalla/mini-redis.git
cd mini-redis
```

**2. Start the server:**
```bash
python server.py
```
You should see:
```
MiniRedis server listening on 127.0.0.1:6380
```

**3. In a second terminal, connect with the included client:**
```bash
python client.py
```
```
MiniRedis ready. Type commands, or QUIT to disconnect.
minredis> SET foo bar
OK
minredis> GET foo
bar
minredis> SET session abc123 EX 5
OK
minredis> TTL session
4.87
minredis> STATS
keys=2, max_keys=1000, hits=1, misses=0, evictions=0, expirations=0
```

**Or skip the custom client and connect with plain netcat** (proves it's a real TCP service, not tied to custom tooling):
```bash
nc 127.0.0.1 6380
```

## Running the tests

Run this from the project root (the `mini-redis/` folder, same level as `store.py`):

```bash
python tests/test_store.py
```

If you have `pytest` installed, you can instead run:
```bash
pip install pytest
python -m pytest tests/ -v
```

Both run the same 9 tests — covering basic operations, TTL expiry, LRU eviction order, and stats tracking.

```
PASSED: test_basic_set_get
PASSED: test_delete
PASSED: test_ttl_expiry
PASSED: test_expire_command_on_existing_key
PASSED: test_expire_on_missing_key_returns_false
PASSED: test_ttl_reporting
PASSED: test_lru_eviction_order
PASSED: test_stats_tracking
PASSED: test_keys_excludes_expired

9/9 tests passed
```

## Design notes / tradeoffs

- **Why `OrderedDict` instead of a hand-rolled hashmap + doubly linked list?** Python's `OrderedDict` already provides O(1) `move_to_end` and O(1) pop-from-front, exactly what LRU needs. Building the linked list manually wouldn't add functionality here, just more code to maintain, though it is the standard approach in languages without a built-in ordered map.
- **Why both passive and active expiry?** Passive-only expiry means expired keys silently sit in memory until someone happens to read them. An active background sweep keeps memory bounded even for keys nobody queries again, the same reasoning real Redis uses.
- **Why thread-per-connection instead of async?** Simpler to read and reason about for a project at this scale. A production version handling many concurrent connections would more likely use `asyncio` or an event loop.

## Possible extensions

- Persistence: snapshot the store to disk on shutdown, reload on startup.
- Additional data types: lists, sets, hashes (currently string values only).
- Pub/sub channels.
- A simple replication mode (primary + read replica).

