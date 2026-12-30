#!/usr/bin/env python3
"""Regression tests for Prometheus label-value escaping in text export.

The legacy ``PrometheusExporter`` (used by the ``export`` command) builds
exposition lines by hand. Label values come from Immich free-text fields
(user names, library names, maintenance action/task), so they may contain
double quotes, backslashes, or newlines. Per the Prometheus text exposition
format those must be escaped as ``\\"``, ``\\\\`` and ``\\n`` respectively;
otherwise a single such name makes the whole scrape unparseable.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

from immich_prometheus_exporter.main import ImmichAPI, PrometheusExporter


def make_exporter() -> PrometheusExporter:
    return PrometheusExporter(ImmichAPI("http://localhost:2283", "test-api-key"))


def test_label_value_quote_backslash_and_newline_are_escaped() -> None:
    exporter = make_exporter()
    exporter._add_metric(
        "immich_user_photos",
        3,
        {"user_id": "u1", "user_name": 'John "JD" Doe\\back\nline2'},
        "Number of photo assets owned by user",
    )

    output = exporter.export_metrics()

    assert (
        'immich_user_photos{user_id="u1",'
        'user_name="John \\"JD\\" Doe\\\\back\\nline2"} 3'
    ) in output
    # The sample must stay on a single exposition line.
    sample_lines = [
        line for line in output.splitlines() if line.startswith("immich_user_photos{")
    ]
    assert len(sample_lines) == 1


def test_plain_label_values_are_unchanged() -> None:
    exporter = make_exporter()
    exporter._add_metric(
        "immich_user_photos",
        3,
        {"user_id": "u1", "user_name": "john_doe"},
        "Number of photo assets owned by user",
    )

    assert 'immich_user_photos{user_id="u1",user_name="john_doe"} 3' in (
        exporter.export_metrics()
    )


def test_user_metrics_escape_free_text_user_name() -> None:
    exporter = make_exporter()
    exporter.api.get_all_users = lambda: [  # type: ignore[method-assign]
        {
            "id": "u1",
            "name": 'Ann "Annie" Lee',
            "isAdmin": False,
            "status": "active",
            "deletedAt": None,
        }
    ]
    exporter.api.get_server_statistics = lambda: {  # type: ignore[method-assign]
        "usageByUser": [{"userId": "u1", "photos": 1}]
    }

    exporter.collect_user_metrics()

    assert 'user_name="Ann \\"Annie\\" Lee"' in exporter.export_metrics()
