"""Flask web UI: upload video, paste caption, pick campaign, view report."""
from __future__ import annotations

import io
import logging
import os
import secrets
import tempfile

from flask import Flask, flash, render_template, request, send_file

from clipcheck.campaigns import ProfileError, list_campaigns, load_campaign
from clipcheck.checks.video import DependencyError, ProbeError
from clipcheck.cli import _UserError, run_check

log = logging.getLogger("clipcheck.web")

MAX_UPLOAD_MB = 500


def create_app(extra_dirs: list | None = None) -> Flask:
    app = Flask(__name__)
    # Sessions only carry flash messages on this local-only app; use a random
    # per-start secret unless the user pins one via CLIPCHECK_SECRET.
    app.secret_key = os.environ.get("CLIPCHECK_SECRET") or secrets.token_hex(32)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
    app.config["CLIPCHECK_EXTRA_DIRS"] = extra_dirs or []
    # Form *fields* (e.g. a pasted caption) share the upload cap, so an absurdly
    # long caption gets a proper campaign-rule FAIL instead of a confusing 413.
    # (Flask does not wire this from app.config, so set it on the request class.)
    from flask.wrappers import Request as _FlaskRequest

    class _ClipCheckRequest(_FlaskRequest):
        max_form_memory_size = MAX_UPLOAD_MB * 1024 * 1024

    app.request_class = _ClipCheckRequest

    @app.route("/", methods=["GET"])
    def index():
        campaigns = list_campaigns(app.config["CLIPCHECK_EXTRA_DIRS"])
        return render_template("index.html", campaigns=campaigns)

    @app.route("/check", methods=["POST"])
    def check():
        campaigns = list_campaigns(app.config["CLIPCHECK_EXTRA_DIRS"])
        campaign_name = request.form.get("campaign", "").strip()
        caption = request.form.get("caption", "")
        upload = request.files.get("video")

        if not campaign_name:
            flash("Please choose a campaign.", "error")
            return render_template("index.html", campaigns=campaigns), 400
        if upload is None or upload.filename == "":
            flash("Please choose a video file to check.", "error")
            return render_template("index.html", campaigns=campaigns), 400

        try:
            campaign = load_campaign(campaign_name, app.config["CLIPCHECK_EXTRA_DIRS"])
        except ProfileError as exc:
            flash(f"Unknown campaign '{campaign_name}'. {exc}", "error")
            return render_template("index.html", campaigns=campaigns), 400

        suffix = os.path.splitext(upload.filename or "")[1] or ".mp4"
        tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
        tmp.close()
        try:
            upload.save(tmp.name)
        except Exception as exc:  # noqa: BLE001 — surface as friendly error
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
            flash(f"Could not save the uploaded file: {exc}", "error")
            return render_template("index.html", campaigns=campaigns), 400

        try:
            report = run_check(tmp.name, caption, campaign)
        except (DependencyError, ProbeError, _UserError) as exc:
            os.unlink(tmp.name)
            flash(str(exc), "error")
            return render_template("index.html", campaigns=campaigns), 400
        except Exception as exc:  # noqa: BLE001 — never leak a traceback to the user
            log.exception("Unexpected error while checking upload")
            os.unlink(tmp.name)
            flash(f"Something went wrong while checking the file: {exc}", "error")
            return render_template("index.html", campaigns=campaigns), 500

        os.unlink(tmp.name)
        report.video_path = upload.filename or "uploaded video"
        return render_template("report.html", report=report,
                               video_name=upload.filename, campaign=campaign_name)

    @app.route("/download/<fmt>", methods=["POST"])
    def download(fmt: str):
        import json as _json
        payload = request.form.get("report_json", "")
        if fmt not in ("html", "json"):
            return "Unknown format", 400
        try:
            data = _json.loads(payload)
            if isinstance(data, str):
                # Tolerate a double-encoded payload (older report pages).
                data = _json.loads(data)
        except ValueError:
            return "Report data was lost — please re-run the check.", 400
        if not isinstance(data, dict):
            return "Report data was lost — please re-run the check.", 400
        # Never trust the client blindly: clamp sizes and coerce types.
        try:
            caption_length = max(0, min(int(data.get("caption_length", 0) or 0), 100000))
        except (TypeError, ValueError):
            caption_length = 0
        checks = data.get("checks", [])
        if not isinstance(checks, list):
            checks = []
        # Rebuild a report object from the serialized dict for export.
        from clipcheck.checks.report import CheckReport
        from clipcheck.checks.video import CheckOutcome
        rep = CheckReport(campaign=str(data.get("campaign", ""))[:200],
                          video_path=str(data.get("video", ""))[:500],
                          caption=" " * caption_length)
        for c in checks:
            if not isinstance(c, dict):
                continue
            rep.add(CheckOutcome(name=str(c.get("name", ""))[:200],
                                 passed=bool(c.get("passed", False)),
                                 detail=str(c.get("detail", ""))[:2000],
                                 fix=str(c.get("fix", ""))[:2000]))
        body = rep.to_html() if fmt == "html" else rep.to_json()
        buf = io.BytesIO(body.encode("utf-8"))
        mimetype = "text/html" if fmt == "html" else "application/json"
        return send_file(buf, as_attachment=True,
                         download_name=f"clipcheck-report.{fmt}",
                         mimetype=mimetype)

    @app.errorhandler(413)
    def too_large(_exc):
        campaigns = list_campaigns(app.config["CLIPCHECK_EXTRA_DIRS"])
        flash(f"File too large — uploads are limited to {MAX_UPLOAD_MB} MB.", "error")
        return render_template("index.html", campaigns=campaigns), 413

    return app
