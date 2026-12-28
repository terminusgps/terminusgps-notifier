import logging
import os
import re
import typing
import urllib.parse

import wialon
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

logger = logging.getLogger(__name__)


class NoTokenProvidedError(Exception):
    """Raised when a Wialon API token was expected but not provided."""


class WialonAPIError(Exception):
    """Raised when a Wialon API call fails."""

    def __init__(self, message, *args, **kwargs) -> None:
        self.message = message
        # 6 = Unknown error
        self._code = int(getattr(message, "_code", 6))
        super().__init__(message, *args, **kwargs)

    @property
    def code(self) -> int:
        return self._code


class Wialon(wialon.api.Wialon):
    """Converts :py:exec:`~wialon.api.WialonError`s to :py:exec:`WialonAPIError`s in :py:meth:`~wialon.api.Wialon.call`."""

    def call(
        self, action_name, *argc, **kwargs
    ) -> dict[str, typing.Any]:  # pragma: no cover
        try:
            result = super().call(action_name, *argc, **kwargs)
        except wialon.api.WialonError as error:
            raise WialonAPIError(error)
        return result


class WialonSession:
    def __init__(
        self,
        scheme: str = "https",
        host: str = "hst-api.wialon.com",
        port: int = 443,
        sid: str | None = None,
        token: str | None = None,
    ) -> None:
        """
        Creates a new Wialon API session.

        :param scheme: Protocol to use during Wialon API calls. Default is ``"https"``.
        :type scheme: str
        :param host: Wialon API host. Default is ``"hst-api.wialon.com"``.
        :type host: str
        :param port: Wialon API port. Default is ``443``.
        :type port: int
        :param sid: Optional Wialon API session id. Continues a Wialon API session if provided.
        :type sid: str | None
        :param token: Optional Wialon API token. Used to login to the Wialon API. Default is :envvar:`WIALON_TOKEN`.
        :type token: str | None
        :returns: Nothing.
        :rtype: None

        """
        self._wialon_api = Wialon(scheme=scheme, host=host, port=port, sid=sid)
        self._token = token or os.getenv("WIALON_TOKEN")
        self._gis_sid = None
        self._uid = None
        self._username = None
        self._logged_in = False

    def __str__(self) -> str:
        return f"WialonSession #{self.id}"

    def __repr__(self) -> str:
        return f"WialonSession(sid={self.id})"

    def __enter__(self) -> "WialonSession":
        """Logs in and creates a new session if no sid was provided, otherwise continues an existing session."""
        if not self.wialon_api.sid:
            if not self._token:
                raise NoTokenProvidedError
            self.login(token=self._token)
        return self

    def __exit__(self, *args) -> None:
        """Logs out of the session if :py:meth:`WialonSession.login` was called, otherwise silently continues the existing session."""
        if self.logged_in:
            self.logout()

    def login(self, token: str) -> None:
        """
        Logs into the Wialon API and creates a new session using ``token``.

        :param token: A valid Wialon API token.
        :type token: str
        :returns: Nothing.
        :rtype: None

        """
        response = self.wialon_api.token_login(token=token, flags=0x1)
        self.wialon_api.sid = response.get("eid")
        self._username = response.get("au")
        self._uid = response.get("user", {}).get("id")
        self._gis_sid = response.get("gis_sid")
        self._logged_in = bool(response.get("eid"))

    def logout(self) -> None:
        """Logs out of the Wialon API session if the session id was set."""
        if self.wialon_api.sid:
            try:
                self.wialon_api.core_logout()
            except wialon.api.WialonError as error:
                logger.exception(error)
            finally:
                self.wialon_api.sid = None
                self._username = None
                self._uid = None
                self._gis_sid = None
                self._logged_in = False

    def set_property(self, prop_name: str, activate: bool = True) -> None:
        """
        Configures parameters of the current session.

        :param prop_name: Property name. Options are ``"skip_nonactive_items"`` and ``"long_values"``.
        :type prop_name: str
        :param activate: Whether to activate the parameter. Default is :py:obj:`True`.
        :type activate: bool
        :returns: Nothing.
        :rtype: None

        """
        if self.wialon_api.sid:
            try:
                self.wialon_api.core_set_session_property(
                    prop_name=prop_name, prop_value=int(activate)
                )
            except wialon.api.WialonError as error:
                logger.exception(error)

    @property
    def wialon_api(self) -> Wialon:
        """:py:obj:`~wialon.api.Wialon` API wrapper."""
        return self._wialon_api

    @property
    def uid(self) -> int | None:
        """Wialon session user id."""
        return self._uid

    @property
    def username(self) -> str | None:
        """Wialon session username."""
        return self._username

    @property
    def gis_sid(self) -> str | None:
        """Wialon session GiS id."""
        return self._gis_sid

    @property
    def id(self) -> str | None:
        """Wialon session id."""
        return self.wialon_api.sid

    @property
    def logged_in(self) -> bool:
        """Returns whether the session called :py:meth:`login`."""
        return self._logged_in


def wialon_session_is_valid(sid: str | None = None) -> bool:
    """
    Returns whether a Wialon session is valid by id.

    :param sid: A Wialon session id. Default is :py:obj:`None`.
    :type sid: str | None
    :raises wialon.api.WialonError: If an unexpected Wialon API error occurred.
    :returns: Whether the Wialon session is valid.
    :rtype: bool

    """
    session = WialonSession(sid=sid)
    try:
        session.wialon_api.avl_evts()
    except wialon.api.WialonError as error:
        if error._code in (1, 1003):  # Invalid session/too many requests
            return False
        raise
    else:
        return True


def generate_txt(user_id: int, message: str) -> str:
    """
    Generates and returns the ``txt`` parameter for a Wialon notification.

    :param user_id: A Wialon user id.
    :type user_id: int
    :param message: A notification message.
    :type message: str
    :returns: A query string.
    :rtype: str

    """
    return urllib.parse.urlencode(
        {
            "user_id": user_id,
            "unit_id": "%UNIT_ID%",
            "message": message,
            "msg_time_int": "%MSG_TIME_INT%",
            "location": "%LOCATION%",
            "unit_name": "%UNIT%",
        },
        safe="%",
        quote_via=urllib.parse.quote,
    )


def generate_act(
    method: str, base: str = "https://api.terminusgps.com/"
) -> list[dict]:
    """
    Generates and returns the ``act`` parameter for a Wialon notification.

    :param method: A notification method.
    :type method: str
    :param base: Base URL.
    :type base: str
    :returns: A list of notification action data.
    :rtype: list[dict]

    """
    url = urllib.parse.urljoin(base, f"/v3/notify/{method}/")
    return [{"t": "push_messages", "p": {"url": url, "get": 0}}]


def validate_e164_phone_number(value: str) -> None:
    """Raises :py:exec:`~django.core.exceptions.ValidationError` if the value wasn't a properly formatted E.164 phone number."""
    if not value:
        raise ValidationError(
            _("E.164 phone number is required, got '%(value)s'"),
            code="invalid",
            params={"value": value},
        )
    pattern = r"^\+[1-9][0-9]{1,14}"
    if not re.fullmatch(pattern, value):
        raise ValidationError(
            _("E.164 phone number must match the pattern: '%(pattern)s'"),
            code="invalid",
            params={"pattern": pattern},
        )


def clean_phones(phones: list[str]) -> list[str]:
    """
    Cleans and returns a list of E.164 format phone numbers.

    :param phones: A list of phone numbers.
    :type phones: list[str]
    :returns: A list of properly formatted E.164 phone numbers.
    :rtype: list[str]

    """
    cleaned: list[str] = []
    for phone in phones:
        try:
            validate_e164_phone_number(phone)
        except ValidationError as e:
            logger.exception(e)
            continue
        else:
            cleaned.append(phone)
    return cleaned


def get_phone_numbers_by_id(unit_id: int, session: WialonSession) -> list[str]:
    """
    Returns a list of unit assigned phone numbers by id.

    :param form: A Wialon notification dispatch form.
    :type form: ~terminusgps_notifier.forms.WialonNotificationDispatchForm
    :param session: Active Wialon API session.
    :type session: ~terminusgps.wialon.session.WialonSession
    :returns: A list of phone numbers.
    :rtype: list[str]

    """
    driver_phones = get_driver_phone_numbers(unit_id, session)
    cfield_phones = get_cfield_phone_numbers(unit_id, session)
    return list(frozenset(driver_phones + cfield_phones))


def get_phones(token: str | None, unit_id: int) -> list[str]:
    """
    Calls the Wialon API and returns a list of phone numbers assigned to a unit.

    Returns an empty list if something went wrong during the Wialon API call.

    :param token: A Wialon API token. If not provided, immediately returns an empty list.
    :type token: str | None
    :param unit_id: A Wialon unit id.
    :type unit_id: int
    :returns: A list of phone numbers assigned to the Wialon unit.
    :rtype: list[str]

    """
    if token is None:
        return []
    with WialonSession(token=token) as session:
        try:
            dirty_phones = get_phone_numbers_by_id(unit_id, session)
        except WialonAPIError as e:
            logger.exception(e)
            return []
        else:
            return clean_phones(dirty_phones)


def get_driver_phone_numbers(
    unit_id: int, session: WialonSession
) -> list[str]:
    """
    Returns a list of the unit's attached driver phone numbers.

    :param unit_id: Wialon unit id.
    :type unit_id: int
    :param session: Active Wialon API session.
    :type session: ~terminusgps.wialon.session.WialonSession
    :returns: A list of phone numbers.
    :rtype: list[str]

    """
    logger.debug(
        "Calling the Wialon API to retrieve driver phones for unit #%s...",
        unit_id,
    )
    try:
        drivers = session.wialon_api.resource_get_unit_drivers(
            **{"unitId": unit_id}
        )
    except WialonAPIError as e:
        logger.exception(e)
        return []
    else:
        return (
            [driver[0].get("ph") for driver in drivers.values()]
            if drivers.values()
            else []
        )


def get_cfield_phone_numbers(
    unit_id: int, session: WialonSession, cfield_key: str = "to_number"
) -> list[str]:
    """
    Returns a list of the unit's attached driver phone numbers.

    :param unit_id: Wialon unit id.
    :type unit_id: int
    :param session: Active Wialon API session.
    :type session: ~terminusgps.wialon.session.WialonSession
    :param cfield_key: Custom field key containing a comma-separated list of phone numbers. Default is :py:obj:`"to_number"`.
    :type cfield_key: str
    :returns: A list of phone numbers.
    :rtype: list[str]

    """
    logger.debug(
        "Calling the Wialon API to retrieve cfield phones for unit #%s...",
        unit_id,
    )
    try:
        response = session.wialon_api.core_search_item(
            **{"id": unit_id, "flags": 8}  # Unit custom fields
        )
    except WialonAPIError as e:
        logger.exception(e)
        return []
    else:
        item = response.get("item", {})
        cfields = item.get("flds", {})
        for cfield in cfields.values():
            if cfield["n"] == cfield_key:
                return (
                    cfield["v"].split(",")
                    if "," in cfield["v"]
                    else [cfield["v"]]
                )
        return []


def create_notification(wialon_sid: str, params: dict) -> dict:
    session = WialonSession(sid=wialon_sid)
    return session.wialon_api.resource_update_notification(**params)
