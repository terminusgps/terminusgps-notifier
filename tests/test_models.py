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
