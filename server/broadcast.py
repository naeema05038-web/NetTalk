def broadcast(raw_bytes, sender_conn, clients):
    """Send to every client except the sender."""
    for conn in clients:
        if conn != sender_conn:
            try:
                conn.send(raw_bytes)
            except:
                pass   # dead socket — handled elsewhere


def send_to_one(name, raw_bytes):
    """Unicast — for /msg."""
    from users import get_socket
    sock = get_socket(name)
    if sock:
        try:
            sock.send(raw_bytes)
            return True
        except:
            return False
    return False