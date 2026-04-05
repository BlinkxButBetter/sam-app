import base64
import binascii
from functools import wraps

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, session, url_for

from . import db
from .dsa import (
    adjacency_by_username,
    bfs_order,
    build_post_comment_forest,
    build_user_interaction_graph,
    dfs_tree_labels,
    recommend_posts,
    recommend_users,
)
from .models import Comment, Post, User
from .toxic_filter import is_toxic_comment


main_bp = Blueprint("main", __name__)
MAX_IMAGE_SIZE_BYTES = 2 * 1024 * 1024


def _build_dsa_insights(current_user_id: int) -> dict:
    posts = Post.query.order_by(Post.created_at.desc()).all()
    users = User.query.order_by(User.username.asc()).all()
    users_by_id = {user.id: user for user in users}

    graph = build_user_interaction_graph(posts, users)
    adjacency = adjacency_by_username(graph, users_by_id)
    bfs_user_ids = bfs_order(graph, current_user_id)
    bfs_usernames = [users_by_id[user_id].username for user_id in bfs_user_ids if user_id in users_by_id]

    forest = build_post_comment_forest(posts, users_by_id)
    dfs_traversal = dfs_tree_labels(forest)

    user_recommendations = recommend_users(graph, current_user_id, users_by_id)
    recommended_user_ids = [entry["user_id"] for entry in user_recommendations]
    post_recommendations = recommend_posts(posts, recommended_user_ids)

    post_recommendation_data = [
        {
            "post_id": post.id,
            "caption": post.caption,
            "author": post.author.username,
            "created_at": post.created_at.isoformat(),
        }
        for post in post_recommendations
    ]

    graph_edges = []
    for user_id, neighbors in graph.items():
        for neighbor_id, weight in neighbors.items():
            if user_id < neighbor_id and user_id in users_by_id and neighbor_id in users_by_id:
                graph_edges.append(
                    {
                        "from": users_by_id[user_id].username,
                        "to": users_by_id[neighbor_id].username,
                        "weight": weight,
                    }
                )

    graph_edges.sort(key=lambda item: (-item["weight"], item["from"], item["to"]))

    return {
        "adjacency": adjacency,
        "graph_edges": graph_edges,
        "bfs_usernames": bfs_usernames,
        "tree_forest": forest,
        "dfs_traversal": dfs_traversal,
        "user_recommendations": user_recommendations,
        "post_recommendations": post_recommendation_data,
    }


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if g.current_user is None:
            return redirect(url_for("main.login"))
        return view_func(*args, **kwargs)

    return wrapped


@main_bp.before_app_request
def load_logged_in_user():
    user_id = session.get("user_id")
    g.current_user = User.query.get(user_id) if user_id else None


@main_bp.route("/")
def index():
    if g.current_user:
        return redirect(url_for("main.feed"))
    return redirect(url_for("main.login"))


@main_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("signup.html")

        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash("Username already exists.", "error")
            return render_template("signup.html")

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Account created. Please log in.", "success")
        return redirect(url_for("main.login"))

    return render_template("signup.html")


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()
        if user is None or not user.check_password(password):
            flash("Invalid username or password.", "error")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user.id
        flash("Logged in successfully.", "success")
        return redirect(url_for("main.feed"))

    return render_template("login.html")


@main_bp.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("main.login"))


@main_bp.route("/feed")
@login_required
def feed():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return render_template("feed.html", posts=posts)


@main_bp.route("/dsa-insights")
@login_required
def dsa_insights():
    insights = _build_dsa_insights(g.current_user.id)
    return render_template("dsa_insights.html", insights=insights)


@main_bp.route("/posts/create", methods=["GET", "POST"])
@login_required
def create_post():
    if request.method == "POST":
        caption = request.form.get("caption", "").strip()
        image_file = request.files.get("image_file")
        image_base64 = None
        image_mime = None

        if not caption:
            flash("Post caption is required.", "error")
            return render_template("create_post.html")

        if image_file and image_file.filename:
            if not image_file.mimetype or not image_file.mimetype.startswith("image/"):
                flash("Only image uploads are allowed.", "error")
                return render_template("create_post.html")

            image_bytes = image_file.read()
            if not image_bytes:
                flash("Uploaded image is empty.", "error")
                return render_template("create_post.html")

            if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
                flash("Image is too large. Max size is 2MB.", "error")
                return render_template("create_post.html")

            image_base64 = base64.b64encode(image_bytes).decode("utf-8")
            image_mime = image_file.mimetype

        post = Post(
            caption=caption,
            image_base64=image_base64,
            image_mime=image_mime,
            user_id=g.current_user.id,
        )
        db.session.add(post)
        db.session.commit()
        flash("Post created.", "success")
        return redirect(url_for("main.feed"))

    return render_template("create_post.html")


@main_bp.route("/posts/<int:post_id>/comments", methods=["POST"])
@login_required
def create_comment(post_id: int):
    content = request.form.get("content", "").strip()
    if not content:
        flash("Comment cannot be empty.", "error")
        return redirect(url_for("main.feed"))

    post = Post.query.get_or_404(post_id)

    if is_toxic_comment(content):
        flash("Toxic comment detected and removed automatically.", "error")
        return redirect(url_for("main.feed"))

    comment = Comment(content=content, user_id=g.current_user.id, post_id=post.id)
    db.session.add(comment)
    db.session.commit()
    flash("Comment added.", "success")
    return redirect(url_for("main.feed"))


@main_bp.post("/api/auth/signup")
def api_signup():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "username already exists"}), 409

    user = User(username=username)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "signup successful"}), 201


@main_bp.post("/api/auth/login")
def api_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    user = User.query.filter_by(username=username).first()
    if user is None or not user.check_password(password):
        return jsonify({"error": "invalid credentials"}), 401

    session.clear()
    session["user_id"] = user.id
    return jsonify({"message": "login successful", "user_id": user.id}), 200


@main_bp.post("/api/auth/logout")
def api_logout():
    session.clear()
    return jsonify({"message": "logout successful"}), 200


@main_bp.get("/api/posts")
def api_list_posts():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    data = [
        {
            "id": post.id,
            "caption": post.caption,
            "image_url": post.image_url,
            "image_base64": post.image_base64,
            "image_mime": post.image_mime,
            "author": post.author.username,
            "created_at": post.created_at.isoformat(),
            "comments": [
                {
                    "id": comment.id,
                    "content": comment.content,
                    "author": comment.author.username,
                    "created_at": comment.created_at.isoformat(),
                }
                for comment in post.comments
            ],
        }
        for post in posts
    ]
    return jsonify(data), 200


@main_bp.post("/api/posts")
def api_create_post():
    if g.current_user is None:
        return jsonify({"error": "authentication required"}), 401

    data = request.get_json(silent=True) or {}
    caption = (data.get("caption") or "").strip()
    image_base64 = (data.get("image_base64") or "").strip() or None
    image_mime = (data.get("image_mime") or "").strip() or None

    if not caption:
        return jsonify({"error": "caption is required"}), 400

    if image_base64 and not image_mime:
        return jsonify({"error": "image_mime is required when image_base64 is provided"}), 400

    if image_base64:
        if not image_mime.startswith("image/"):
            return jsonify({"error": "image_mime must be an image type"}), 400

        try:
            image_bytes = base64.b64decode(image_base64, validate=True)
        except (ValueError, binascii.Error):
            return jsonify({"error": "invalid base64 image payload"}), 400

        if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
            return jsonify({"error": "image too large, max 2MB"}), 400

    post = Post(
        caption=caption,
        image_base64=image_base64,
        image_mime=image_mime,
        user_id=g.current_user.id,
    )
    db.session.add(post)
    db.session.commit()

    return jsonify({"message": "post created", "post_id": post.id}), 201


@main_bp.get("/api/posts/<int:post_id>/comments")
def api_list_comments(post_id: int):
    post = Post.query.get_or_404(post_id)
    data = [
        {
            "id": comment.id,
            "content": comment.content,
            "author": comment.author.username,
            "created_at": comment.created_at.isoformat(),
        }
        for comment in post.comments
    ]
    return jsonify(data), 200


@main_bp.post("/api/posts/<int:post_id>/comments")
def api_create_comment(post_id: int):
    if g.current_user is None:
        return jsonify({"error": "authentication required"}), 401

    post = Post.query.get_or_404(post_id)
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()

    if not content:
        return jsonify({"error": "content is required"}), 400

    if is_toxic_comment(content):
        return jsonify({"message": "toxic comment removed", "comment_removed": True}), 200

    comment = Comment(content=content, user_id=g.current_user.id, post_id=post.id)
    db.session.add(comment)
    db.session.commit()

    return jsonify({"message": "comment created", "comment_id": comment.id, "comment_removed": False}), 201


@main_bp.get("/api/dsa/insights")
@login_required
def api_dsa_insights():
    insights = _build_dsa_insights(g.current_user.id)
    return jsonify(insights), 200
