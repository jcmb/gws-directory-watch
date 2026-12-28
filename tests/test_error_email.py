"""Error alert email formatting tests."""

from gws_directory_watch.report.error_email import (
    format_error_html,
    format_error_subject,
    format_error_text,
)


def test_error_subject_and_bodies():
    err = RuntimeError("No valid OAuth token at /opt/secrets/token.json")
    subject = format_error_subject(err)
    assert subject.startswith("[GWS Directory] ERROR:")
    assert "OAuth token" in subject

    text = format_error_text(
        error=err,
        config_path="/opt/gws-directory-watch/config.yaml",
        backend="people",
        tb="Traceback (most recent call last):\n  ...\n",
    )
    assert "run failed" in text
    assert "people" in text
    assert "OAuth token" in text
    assert "Traceback" in text

    html = format_error_html(
        error=err,
        config_path="/opt/config.yaml",
        backend="people",
        tb="<script>x</script>",
    )
    assert "&lt;script&gt;" in html
    assert "run failed" in html
