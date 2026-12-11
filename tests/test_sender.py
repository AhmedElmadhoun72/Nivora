import asyncio

from telethon import errors
from scripts import send_groups


def test_sender_sends_each_group_exact_message(monkeypatch):
    class Group:
        left = False
    monkeypatch.setattr(send_groups, "Chat", Group)
    class Client:
        def __init__(self):
            self.sent = []
        async def is_user_authorized(self):
            return True
        async def get_entity(self, username):
            group = Group()
            group.username = username
            return group
        async def send_file(self, entity, file, **kwargs):
            self.sent.append((entity.username, kwargs.pop("caption"), kwargs))
    client = Client()
    assert asyncio.run(send_groups.send_all(client, "نص تجريبي")) == 0
    assert [item[0] for item in client.sent] == list(send_groups.GROUPS)
    assert all(message == "نص تجريبي" and kwargs["parse_mode"] is None for _, message, kwargs in client.sent)


def test_restriction_stops_further_messages(monkeypatch):
    class Group:
        left = False
    monkeypatch.setattr(send_groups, "Chat", Group)
    class Client:
        def __init__(self):
            self.lookups = 0
        async def is_user_authorized(self):
            return True
        async def get_entity(self, username):
            self.lookups += 1
            return Group()
        async def send_file(self, *args, **kwargs):
            raise errors.FloodWaitError(request=None, capture=7200)
    client = Client()
    assert asyncio.run(send_groups.send_all(client, "message")) == send_groups.RESTRICTED
    assert client.lookups == 1


def test_skips_broadcast_and_continues(monkeypatch):
    class Group:
        left = False
    class Channel:
        megagroup = False
    monkeypatch.setattr(send_groups, "Chat", Group)
    monkeypatch.setattr(send_groups, "Channel", Channel)
    class Client:
        def __init__(self): self.sent = 0
        async def is_user_authorized(self): return True
        async def get_entity(self, username):
            return Channel() if username == send_groups.GROUPS[0] else Group()
        async def send_file(self, *args, **kwargs): self.sent += 1
    client = Client()
    assert asyncio.run(send_groups.send_all(client, "message")) == 1
    assert client.sent == len(send_groups.GROUPS) - 1


def test_added_only_targets_exact_groups(monkeypatch):
    class Group:
        left = False
    monkeypatch.setattr(send_groups, 'Chat', Group)

    class Client:
        def __init__(self): self.lookups = []
        async def is_user_authorized(self): return True
        async def get_entity(self, username):
            self.lookups.append(username)
            return Group()
        async def send_file(self, *args, **kwargs): pass

    client = Client()
    assert asyncio.run(send_groups.send_all(client, 'message', send_groups.ADDED_GROUPS)) == 0
    assert client.lookups == ['nseratt', 'samsung_lphone', 'GazaSouq', 'wwwgazacom', 'gazaopenstore']
    assert set(send_groups.ADDED_GROUPS).issubset(send_groups.GROUPS)


def test_banned_group_not_scheduled():
    assert 'GazaShop2025' not in send_groups.GROUPS
    assert 'Gazaweapon56' not in send_groups.GROUPS
