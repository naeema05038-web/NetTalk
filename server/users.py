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