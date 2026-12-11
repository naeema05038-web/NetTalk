import json

# Message types
JOIN    = "join"
MSG     = "msg"
LEAVE   = "leave"
USERS   = "users"
PRIVATE = "private"
NICK    = "nick"
QUIT    = "quit"
ERROR   = "error"


def encode(msg_dict):
    """Convert a dict to newline-terminated JSON bytes."""
    json_str = json.dumps(msg_dict)
    return (json_str + "\n").encode("utf-8")


def decode(raw_bytes):
    """Convert newline-terminated JSON bytes to a dict."""
    text = raw_bytes.decode("utf-8").strip()
    return json.loads(text)