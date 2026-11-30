from .connection import execute, query


def create(name, contact, body):
    execute("INSERT INTO messages (name, contact, body) VALUES (%s, %s, %s)", (name, contact, body))


def all_messages():
    return query("SELECT * FROM messages ORDER BY is_read, created_at DESC")


def mark_read(message_id):
    execute("UPDATE messages SET is_read = TRUE WHERE id = %s", (message_id,))


def delete(message_id):
    execute("DELETE FROM messages WHERE id = %s", (message_id,))
