import logging

from django.db import transaction
from django_rq import job

from terminusgps_notifier import models

logger = logging.getLogger(__name__)


@job
@transaction.atomic
def reset_messages_count(profile_pk):
    try:
        logger.debug("Resetting messages count for profile #%s...", profile_pk)
        profile = models.Profile.objects.get(pk=profile_pk)
        profile.messages_count = 0
        profile.save(update_fields=["messages_count"])
        logger.debug("Messages count for profile #%s was reset", profile_pk)
    except models.Profile.DoesNotExist:
        logger.error("Failed to retrieve profile by id: #%s", profile_pk)
