import pytest

from terminusgps_notifier.models import Profile


@pytest.fixture
def profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)


@pytest.mark.django_db(transaction=True)
def test_get_wialon_destination_phone_numbers_no_token(profile):
    result = profile.get_wialon_destination_phone_numbers(12345678)
    assert len(result) == 0


@pytest.mark.django_db(transaction=True)
def test_set_wialon_api_token_and_save(profile):
    for token in ("super_secure_token1!", "another_secure_token1!"):
        profile.set_wialon_api_token_and_save(token)
        profile.refresh_from_db()
        assert profile.token == token


@pytest.mark.django_db(transaction=True)
def test_update_messages_count_and_save(profile):
    profile.messages_count = 0
    profile.messages_limit = 500
    profile.save(update_fields=["messages_count", "messages_limit"])
    assert profile.messages_count == 0
    assert profile.messages_limit == 500
    profile.update_messages_count_and_save(1)
    profile.refresh_from_db()
    assert profile.messages_count == 1


@pytest.mark.django_db(transaction=True)
def test_has_available_messages(profile):
    profile.messages_count = 499
    profile.messages_limit = 500
    profile.save(update_fields=["messages_count", "messages_limit"])
    profile.refresh_from_db()
    assert profile.has_available_messages()
    profile.messages_count = 500
    profile.messages_limit = 500
    profile.save(update_fields=["messages_count", "messages_limit"])
    profile.refresh_from_db()
    assert not profile.has_available_messages()
    profile.messages_count = -1
    profile.messages_count = 500
    profile.save(update_fields=["messages_count", "messages_limit"])
    profile.refresh_from_db()
    assert not profile.has_available_messages()
    profile.messages_count = 0
    profile.messages_limit = 0
    profile.save(update_fields=["messages_count", "messages_limit"])
    profile.refresh_from_db()
    assert not profile.has_available_messages()
