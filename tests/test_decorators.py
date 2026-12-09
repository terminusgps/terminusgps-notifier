import pytest
from django.http import Http404

from terminusgps_notifier.decorators import get_wialon_api_token_from_user
from terminusgps_notifier.models import Profile


@pytest.fixture
def profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_no_profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser_0", password="super_secure_password1!"
    )
    with pytest.raises(Http404):
        get_wialon_api_token_from_user(user)


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_no_token(profile):
    profile.token = None
    profile.save(update_fields=["token"])
    profile.refresh_from_db()
    assert get_wialon_api_token_from_user(profile.user) is None


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_success(profile):
    profile.set_wialon_api_token_and_save("abc123")
    profile.refresh_from_db()
    assert get_wialon_api_token_from_user(profile.user) == "abc123"
