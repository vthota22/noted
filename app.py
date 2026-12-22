import os

from flask import Flask, jsonify, render_template, request

from database import connection


COLORS = {"butter", "sage", "rose", "sky", "lilac"}


def create_app(test_config=None):
    app = Flask(__name__)
    if test_config:
        app.config.update(test_config)

    with connection() as db:
        db.initialize()

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        return response

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/health")
    def health():
        with connection() as db:
            db.execute("SELECT 1").fetchone()
        return jsonify(status="ok")

    @app.get("/api/notes")
    def list_notes():
        query = request.args.get("q", "").strip()[:120]
        rank_text = request.args.get("rank", "")
        if rank_text and rank_text not in {"1", "2", "3", "4", "5"}:
            return jsonify(error="Rank must be a whole number from 1 to 5."), 400
        sort = request.args.get("sort", "rank")
        if sort not in {"rank", "newest", "oldest", "title"}:
            return jsonify(error="That sorting option is not supported."), 400
        with connection() as db:
            notes = db.list_notes(query, int(rank_text) if rank_text else None, sort)
        return jsonify(notes=notes)

    @app.post("/api/notes")
    def create_note():
        payload, error = validate_note(request.get_json(silent=True))
        if error:
            return jsonify(error=error), 400
        with connection() as db:
            note = db.create_note(**payload)
        return jsonify(note=note), 201

    @app.patch("/api/notes/<int:note_id>")
    def update_note(note_id):
        payload, error = validate_note(request.get_json(silent=True))
        if error:
            return jsonify(error=error), 400
        with connection() as db:
            note = db.update_note(note_id, **payload)
        if note is None:
            return jsonify(error="This note could not be found."), 404
        return jsonify(note=note)

    @app.delete("/api/notes/<int:note_id>")
    def delete_note(note_id):
        with connection() as db:
            deleted = db.delete_note(note_id)
        if not deleted:
            return jsonify(error="This note could not be found."), 404
        return "", 204

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify(error="This resource could not be found."), 404
        return error

    return app


def validate_note(data):
    if not isinstance(data, dict):
        return None, "Please send a valid note."
    title = data.get("title", "")
    content = data.get("content", "")
    rank = data.get("rank")
    color = data.get("color", "butter")
    if not isinstance(title, str) or not title.strip():
        return None, "Give your note a title."
    if not isinstance(content, str) or not content.strip():
        return None, "Add a little detail to your note."
    title = title.strip()
    content = content.strip()
    if len(title) > 120:
        return None, "Keep the title to 120 characters or fewer."
    if len(content) > 10000:
        return None, "Keep the note to 10,000 characters or fewer."
    if isinstance(rank, bool) or not isinstance(rank, int) or not 1 <= rank <= 5:
        return None, "Choose a rank from 1 to 5."
    if color not in COLORS:
        return None, "Choose one of the available note colors."
    return {"title": title, "content": content, "rank": rank, "color": color}, None


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), debug=False)
