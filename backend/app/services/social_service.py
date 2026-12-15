"""Social networking service."""

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.social import (
    Comment,
    Follow,
    Like,
    Post,
    PostMedia,
    Reel,
    Save,
    Share,
)
from app.models.recipe import Recipe
from app.models.user import User
from app.schemas.social import (
    CommentCreate,
    LikeCreate,
    PostCreate,
    PostUpdate,
    ReelCreate,
    SaveCreate,
)


def create_post(db: Session, author: User, data: PostCreate, media_urls: list = None) -> Post:
    post = Post(author_id=author.id, caption=data.caption, is_public=data.is_public)
    db.add(post)
    db.flush()
    for idx, url in enumerate(media_urls or []):
        db.add(PostMedia(post_id=post.id, media_type="image", file_url=url, sort_order=idx))
    db.commit()
    db.refresh(post)
    return post


def list_posts(db: Session, skip: int = 0, limit: int = 20, current_user: Optional[User] = None):
    q = db.query(Post).filter(Post.is_deleted == False, Post.is_public == True)  # noqa: E712
    posts = q.order_by(Post.created_at.desc()).offset(skip).limit(limit).all()
    return _enrich_posts(db, posts, current_user)


def get_post(db: Session, post_id: UUID, current_user: Optional[User] = None) -> Optional[Post]:
    post = db.query(Post).filter(Post.id == post_id, Post.is_deleted == False).first()  # noqa: E712
    if not post:
        return None
    return _enrich_posts(db, [post], current_user)[0]


def _enrich_posts(db, posts, current_user):
    liked_ids = set()
    saved_ids = set()
    if current_user:
        likes = db.query(Like.post_id).filter(Like.user_id == current_user.id).all()
        liked_ids = {l[0] for l in likes}
        saves = db.query(Save.post_id).filter(Save.user_id == current_user.id).all()
        saved_ids = {s[0] for s in saves}
    out = []
    for p in posts:
        media = db.query(PostMedia).filter(PostMedia.post_id == p.id).order_by(PostMedia.sort_order).all()
        out.append({
            "id": str(p.id),
            "author_id": str(p.author_id),
            "caption": p.caption,
            "is_public": p.is_public,
            "likes_count": p.likes_count,
            "comments_count": p.comments_count,
            "shares_count": p.shares_count,
            "saves_count": p.saves_count,
            "views_count": p.views_count,
            "created_at": p.created_at.isoformat(),
            "media": [
                {
                    "id": str(m.id),
                    "media_type": m.media_type,
                    "file_url": m.file_url,
                    "thumbnail_url": m.thumbnail_url,
                    "duration_seconds": m.duration_seconds,
                    "width": m.width,
                    "height": m.height,
                    "sort_order": m.sort_order,
                } for m in media
            ],
            "is_liked": p.id in liked_ids,
            "is_saved": p.id in saved_ids,
        })
    return out


def toggle_like(db: Session, user: User, data: LikeCreate) -> bool:
    if data.post_id:
        existing = db.query(Like).filter(Like.user_id == user.id, Like.post_id == data.post_id).first()
        if existing:
            db.delete(existing)
            post = db.query(Post).filter(Post.id == data.post_id).first()
            if post: post.likes_count = max(0, post.likes_count - 1)
            db.commit()
            return False
        db.add(Like(user_id=user.id, post_id=data.post_id))
        post = db.query(Post).filter(Post.id == data.post_id).first()
        if post: post.likes_count += 1
        db.commit()
        return True
    elif data.recipe_id:
        existing = db.query(Like).filter(Like.user_id == user.id, Like.recipe_id == data.recipe_id).first()
        if existing:
            db.delete(existing)
            recipe = db.query(Recipe).filter(Recipe.id == data.recipe_id).first()
            if recipe: recipe.likes_count = max(0, recipe.likes_count - 1)
            db.commit()
            return False
        db.add(Like(user_id=user.id, recipe_id=data.recipe_id))
        recipe = db.query(Recipe).filter(Recipe.id == data.recipe_id).first()
        if recipe: recipe.likes_count += 1
        db.commit()
        return True
    elif data.reel_id:
        existing = db.query(Like).filter(Like.user_id == user.id, Like.reel_id == data.reel_id).first()
        if existing:
            db.delete(existing)
            reel = db.query(Reel).filter(Reel.id == data.reel_id).first()
            if reel: reel.likes_count = max(0, reel.likes_count - 1)
            db.commit()
            return False
        db.add(Like(user_id=user.id, reel_id=data.reel_id))
        reel = db.query(Reel).filter(Reel.id == data.reel_id).first()
        if reel: reel.likes_count += 1
        db.commit()
        return True
    return False


def toggle_save(db: Session, user: User, data: SaveCreate) -> bool:
    if data.post_id:
        existing = db.query(Save).filter(Save.user_id == user.id, Save.post_id == data.post_id).first()
        if existing:
            db.delete(existing)
            post = db.query(Post).filter(Post.id == data.post_id).first()
            if post: post.saves_count = max(0, post.saves_count - 1)
            db.commit()
            return False
        db.add(Save(user_id=user.id, post_id=data.post_id))
        post = db.query(Post).filter(Post.id == data.post_id).first()
        if post: post.saves_count += 1
        db.commit()
        return True
    elif data.recipe_id:
        existing = db.query(Save).filter(Save.user_id == user.id, Save.recipe_id == data.recipe_id).first()
        if existing:
            db.delete(existing)
            recipe = db.query(Recipe).filter(Recipe.id == data.recipe_id).first()
            if recipe: recipe.saves_count = max(0, recipe.saves_count - 1)
            db.commit()
            return False
        db.add(Save(user_id=user.id, recipe_id=data.recipe_id))
        recipe = db.query(Recipe).filter(Recipe.id == data.recipe_id).first()
        if recipe: recipe.saves_count += 1
        db.commit()
        return True
    elif data.reel_id:
        existing = db.query(Save).filter(Save.user_id == user.id, Save.reel_id == data.reel_id).first()
        if existing:
            db.delete(existing)
            reel = db.query(Reel).filter(Reel.id == data.reel_id).first()
            if reel: reel.saves_count = max(0, reel.saves_count - 1)
            db.commit()
            return False
        db.add(Save(user_id=user.id, reel_id=data.reel_id))
        reel = db.query(Reel).filter(Reel.id == data.reel_id).first()
        if reel: reel.saves_count += 1
        db.commit()
        return True
    return False


def create_comment(db: Session, user: User, data: CommentCreate) -> Comment:
    comment = Comment(
        author_id=user.id,
        post_id=data.post_id,
        reel_id=data.reel_id,
        parent_id=data.parent_id,
        content=data.content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


def follow_user(db: Session, follower: User, followee_id: UUID) -> bool:
    if follower.id == followee_id:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")
    followee = db.query(User).filter(User.id == followee_id, User.is_deleted == False).first()  # noqa: E712
    if not followee:
        raise HTTPException(status_code=404, detail="User not found")
    existing = db.query(Follow).filter(Follow.follower_id == follower.id, Follow.followee_id == followee_id).first()
    if existing:
        db.delete(existing)
        followee.followers_count = max(0, followee.followers_count - 1)
        db.commit()
        return False
    db.add(Follow(follower_id=follower.id, followee_id=followee_id))
    followee.followers_count += 1
    db.commit()
    return True


def create_reel(db: Session, author: User, data: ReelCreate) -> Reel:
    reel = Reel(
        author_id=author.id,
        caption=data.caption,
        video_url=data.video_url,
        thumbnail_url=data.thumbnail_url,
        duration_seconds=data.duration_seconds,
        is_public=data.is_public,
        linked_recipe_id=data.linked_recipe_id,
    )
    db.add(reel)
    db.commit()
    db.refresh(reel)
    return reel
