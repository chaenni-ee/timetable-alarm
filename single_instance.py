import socket

import storage

_lock_socket = None


def acquire_lock(port=51823):
    """Returns True if this is the only running instance, False if another
    instance already holds the lock (bound to a local-only port)."""
    global _lock_socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(('127.0.0.1', port))
        s.listen(1)
    except OSError as e:
        s.close()
        storage._log(f"LOCK: failed to acquire ({e!r}) -> another instance is running")
        return False
    _lock_socket = s  # keep reference alive for the process lifetime
    storage._log("LOCK: acquired, this is the sole instance")
    return True
