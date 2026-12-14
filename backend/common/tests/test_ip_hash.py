from common.ip_hash import hash_ip


def test_hash_ip_is_stable_for_one_secret(settings):
    settings.IP_HASH_SECRET = "secret-a"
    first = hash_ip("1.2.3.4")
    assert first == hash_ip("1.2.3.4")
    assert len(first) == 32
    assert first != hash_ip("1.2.3.5")


def test_hash_ip_changes_with_the_secret(settings):
    settings.IP_HASH_SECRET = "secret-a"
    a = hash_ip("1.2.3.4")
    settings.IP_HASH_SECRET = "secret-b"
    assert hash_ip("1.2.3.4") != a


def test_hash_ip_of_empty_ip_is_empty():
    assert hash_ip("") == ""
