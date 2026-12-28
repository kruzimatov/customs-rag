"""In-memory stand-in for app.api.store.Store with the same methods, so route tests need no database."""
from datetime import UTC, datetime

from app.api.schemas import Citation, Conversation, Message
from app.api.settings import NEW_CHAT_TITLE
from app.api.store import Code, User


class FakeStore:
    def __init__(self, corpus: dict[str, Citation] | None = None):
        self.codes: dict[str, Code] = {}
        self.traces: dict[str, dict | None] = {}
        self.users: dict[str, User] = {}
        self.sessions: dict[str, tuple[str, str, datetime]] = {}
        self.chats: dict[str, tuple[str, Conversation]] = {}
        self.msgs: dict[str, list[Message]] = {}
        self.keys: dict[str, bytes | None] = {}
        self.corpus = corpus or {}
        self.costs: list[float | None] = []  # cost_usd of each saved answer

    def get_code(self, email):
        return self.codes.get(email)

    def save_code(self, email, code_hash, expires_at):
        self.codes[email] = Code(code_hash=code_hash, expires_at=expires_at, tries=0, sent_at=datetime.now(UTC))

    def add_try(self, email):
        self.codes[email].tries += 1

    def delete_code(self, email):
        self.codes.pop(email, None)

    def user_by_email(self, email, new_id):
        found = next((u for u in self.users.values() if u.email == email), None)
        if found is None:
            found = self.users[new_id] = User(id=new_id, email=email, name=None, surname=None, avatar_url=None, key_last4=None)
        return found

    def add_session(self, token_hash, user_id, csrf_token, expires_at):
        self.sessions[token_hash] = (user_id, csrf_token, expires_at)

    def session(self, token_hash):
        user_id, csrf, expires_at = self.sessions.get(token_hash, (None, None, None))
        if user_id not in self.users or self.users[user_id].blocked or expires_at <= datetime.now(UTC):
            return None
        return self.users[user_id], csrf, expires_at

    def extend_session(self, token_hash, expires_at):
        user_id, csrf, _ = self.sessions[token_hash]
        self.sessions[token_hash] = (user_id, csrf, expires_at)

    def delete_session(self, token_hash):
        self.sessions.pop(token_hash, None)

    def set_profile(self, user_id, name, surname):
        self.users[user_id] = self.users[user_id].model_copy(update={"name": name, "surname": surname})

    def set_avatar(self, user_id, url):
        self.users[user_id] = self.users[user_id].model_copy(update={"avatar_url": url})

    def set_key(self, user_id, encrypted, last4):
        self.keys[user_id] = encrypted
        self.users[user_id].key_last4 = last4

    def key(self, user_id):
        return self.keys.get(user_id)

    def delete_user(self, user_id):
        self.users.pop(user_id)
        for cid in [cid for cid, (uid, _) in self.chats.items() if uid == user_id]:
            self.chats.pop(cid)
            self.msgs.pop(cid, None)

    def conversations(self, user_id):
        own = [c for uid, c in self.chats.values() if uid == user_id]
        return sorted(own, key=lambda c: c.updated_at, reverse=True)

    def conversation(self, user_id, conversation_id):
        uid, c = self.chats.get(conversation_id, (None, None))
        return c if uid == user_id else None

    def add_conversation(self, user_id, conversation_id, title):
        c = Conversation(id=conversation_id, title=title, updated_at=datetime.now(UTC))
        self.chats[conversation_id] = (user_id, c)
        return c

    def rename(self, user_id, conversation_id, title):
        c = self.conversation(user_id, conversation_id)
        if c:
            c.title = title
        return c

    def delete_conversation(self, user_id, conversation_id):
        if self.conversation(user_id, conversation_id) is None:
            return False
        self.chats.pop(conversation_id)
        self.msgs.pop(conversation_id, None)
        return True

    def messages(self, conversation_id):
        return list(self.msgs.get(conversation_id, []))

    def add_exchange(self, conversation_id, question, answer, title, cost_usd=None, trace=None):
        self.costs.append(cost_usd)
        self.traces[answer.id] = trace
        self.msgs.setdefault(conversation_id, []).extend([question, answer])
        c = self.chats[conversation_id][1]
        c.updated_at = answer.created_at
        if c.title == NEW_CHAT_TITLE:
            c.title = title
        return c

    def server_cost_today(self):
        return sum(c or 0 for c in self.costs)

    def set_feedback(self, user_id, message_id, rating, comment):
        for cid, (uid, _) in self.chats.items():
            for m in self.msgs.get(cid, []):
                if uid == user_id and m.id == message_id and m.role == "assistant":
                    m.feedback = rating
                    return True
        return False

    def citations(self, ids):
        return [self.corpus[i] for i in ids if i in self.corpus]
