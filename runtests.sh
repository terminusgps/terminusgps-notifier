#!/usr/bin/env bash

uv run pytest \
    --cov-report term:skip-covered \
    --cov-report html:cov_html \
    --cov=terminusgps_notifier/ \
    -n auto \
    tests/
