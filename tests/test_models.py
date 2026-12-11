import pytest

from terminusgps_notifier.models import DispatchLog, Profile


@pytest.fixture
def profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)


@pytest.fixture
def dispatchlog(profile):
    return DispatchLog.objects.create(
        user_id=profile.user.pk,
        unit_id=1,
        message="test",
        msg_time_int=0,
        phones=["+15555555555"],
        method="sms",
    )


@pytest.mark.django_db(transaction=True)
def test_profile_str(profile):
    """Fails if Profile.__str__() returns anything other than Profile.user.__str__()."""
    assert str(profile) == str(profile.user)


@pytest.mark.django_db(transaction=True)
def test_profile_get_wialon_destination_phone_numbers_no_token(profile):
    phones = profile.get_wialon_destination_phone_numbers(12345678)
    assert len(phones) == 0


@pytest.mark.django_db(transaction=True)
def test_profile_set_wialon_api_token_and_save(profile):
    for token in ("super_secure_token1!", "another_secure_token1!"):
        profile.set_wialon_api_token_and_save(token)
        profile.refresh_from_db()
        assert profile.token == token


@pytest.mark.django_db(transaction=True)
def test_profile_update_messages_count_and_save(profile):
    profile.messages_count = 0
    profile.messages_limit = 500
    profile.save(update_fields=["messages_count", "messages_limit"])
    profile.update_messages_count_and_save(1)
    profile.refresh_from_db()
    assert profile.messages_count == 1


@pytest.mark.django_db(transaction=True)
def test_profile_reset_messages_count_and_save(profile):
    profile.messages_count = 500
    profile.messages_limit = 500
    profile.save(update_fields=["messages_count", "messages_limit"])
    profile.reset_messages_count_and_save()
    profile.refresh_from_db()
    assert profile.messages_count == 0


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "messages_count,messages_limit,result",
    [(499, 500, True), (500, 500, False), (501, 500, False), (0, 0, False)],
)
def test_profile_has_available_messages(
    messages_count, messages_limit, result, profile
):
    profile.messages_count = messages_count
    profile.messages_limit = messages_limit
    profile.save(update_fields=["messages_count", "messages_limit"])
    profile.refresh_from_db()
    assert profile.has_available_messages() == result


@pytest.mark.django_db(transaction=True)
def test_dispatchlog_get_profile(dispatchlog, profile):
    assert dispatchlog.get_profile() == profile


@pytest.mark.django_db(transaction=True)
def test_dispatchlog_str(dispatchlog, profile):
    assert str(dispatchlog) == f"DispatchLog #{dispatchlog.pk}"


@pytest.mark.django_db(transaction=True)
def test_dispatchlog_profile_does_not_exist(dispatchlog):
    dispatchlog.user_id = 0
    dispatchlog.save(update_fields=["user_id"])
    dispatchlog.refresh_from_db()
    assert dispatchlog.get_profile() is None
