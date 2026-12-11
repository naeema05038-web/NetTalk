# User registry: name -> socket
users = {}

def add_user(name, conn):
    users[name] = conn

def remove_user(name):
    users.pop(name, None)

def get_socket(name):
    return users.get(name)

def all_users():
    return list(users.keys())

def is_taken(name):
    return name in users

def rename_user(old_name, new_name, conn):
    """Rename a user, keeping the same socket."""
    if old_name in users and new_name not in users:
        users.pop(old_name)
        users[new_name] = conn
        return True
    return False