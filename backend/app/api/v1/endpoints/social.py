"""Social networking endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse

from app.core.dependencies import bearer_scheme, get_current_user, get_optional_user
from app.core.database import get_db
from app.models.social import Post, Reel
from app.models.user import User
from app.schemas.social import (
    CommentCreate,
    CommentOut,
    FollowCreate,
    FollowOut,
    LikeCreate,
    LikeOut,
    PostCreate,
    PostOut,
    PostUpdate,
    ReelCreate,
    ReelOut,
    SaveCreate,
    SaveOut,
)
from app.services.social_service import (
    create_comment,
    create_post,
    create_reel,
    follow_user,
    get_post,
    list_posts,
    toggle_like,
    toggle_save,
)
from sqlalchemy.orm import Session

router = APIRouter(tags=["social"])


@router.get("/posts", response_model=List[PostOut])
def list_posts_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    return list_posts(db, skip=skip, limit=limit, current_user=current_user)


@router.post("/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_post_endpoint(
    data: PostCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    credentials=Depends(bearer_scheme),
):
    post = create_post(db, current_user, data)
    # enrich
    from app.services.social_service import _enrich_posts
    return _enrich_posts(db, [post], current_user)[0]


@router.get("/posts/{post_id}", response_model=PostOut)
def get_post_endpoint(
    post_id: UUID,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    post = get_post(db, post_id, current_user)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


@router.patch("/posts/{post_id}", response_model=PostOut)
def update_post_endpoint(
    post_id: UUID,
    data: PostUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = db.query(Post).filter(Post.id == post_id, Post.author_id == current_user.id, Post.is_deleted == False).first()  # noqa: E712
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(post, field, value)
    db.commit()
    db.refresh(post)
    from app.services.social_service import _enrich_posts
    return _enrich_posts(db, [post], current_user)[0]


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post_endpoint(
    post_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = db.query(Post).filter(Post.id == post_id, Post.author_id == current_user.id, Post.is_deleted == False).first()  # noqa: E712
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    post.is_deleted = True
    db.commit()
    return JSONResponse(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/reels", response_model=ReelOut, status_code=status.HTTP_201_CREATED)
def create_reel_endpoint(
    data: ReelCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reel = create_reel(db, current_user, data)
    return {
        "id": str(reel.id),
        "author_id": str(reel.author_id),
        "caption": reel.caption,
        "video_url": reel.video_url,
        "thumbnail_url": reel.thumbnail_url,
        "duration_seconds": reel.duration_seconds,
        "is_public": reel.is_public,
        "likes_count": reel.likes_count,
        "comments_count": reel.comments_count,
        "shares_count": reel.shares_count,
        "saves_count": reel.saves_count,
        "views_count": reel.views_count,
        "linked_recipe_id": reel.linked_recipe_id,
        "ai_extracted": reel.ai_extracted,
        "created_at": reel.created_at.isoformat(),
        "is_liked": False,
        "is_saved": False,
    }


@router.get("/reels", response_model=List[ReelOut])
def list_reels_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    q = db.query(Reel).filter(Reel.is_deleted == False, Reel.is_public == True).order_by(Reel.created_at.desc())  # noqa: E712
    reels = q.offset(skip).limit(limit).all()
    liked_ids = set()
    saved_ids = set()
    if current_user:
        from app.models.social import Like, Save
        liked_ids = {l[0] for l in db.query(Like.reel_id).filter(Like.user_id == current_user.id).all()}
        saved_ids = {s[0] for s in db.query(Save.reel_id).filter(Save.user_id == current_user.id).all()}
    return [
        {
            "id": str(r.id),
            "author_id": str(r.author_id),
            "caption": r.caption,
            "video_url": r.video_url,
            "thumbnail_url": r.thumbnail_url,
            "duration_seconds": r.duration_seconds,
            "is_public": r.is_public,
            "likes_count": r.likes_count,
            "comments_count": r.comments_count,
            "shares_count": r.shares_count,
            "saves_count": r.saves_count,
            "views_count": r.views_count,
            "linked_recipe_id": r.linked_recipe_id,
            "ai_extracted": r.ai_extracted,
            "created_at": r.created_at.isoformat(),
            "is_liked": r.id in liked_ids,
            "is_saved": r.id in saved_ids,
        }
        for r in reels
    ]


@router.post("/posts/{post_id}/like", response_model=LikeOut)
def like_post(
    post_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    liked = toggle_like(db, current_user, LikeCreate(post_id=post_id))
    return {"liked": liked}


@router.post("/posts/{post_id}/save", response_model=SaveOut)
def save_post(
    post_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    saved = toggle_save(db, current_user, SaveCreate(post_id=post_id))
    return {"saved": saved}


@router.post("/recipes/{recipe_id}/like", response_model=LikeOut)
def like_recipe_endpoint(
    recipe_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    liked = toggle_like(db, current_user, LikeCreate(recipe_id=recipe_id))
    return {"liked": liked}


@router.post("/recipes/{recipe_id}/save", response_model=SaveOut)
def save_recipe_endpoint(
    recipe_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    saved = toggle_save(db, current_user, SaveCreate(recipe_id=recipe_id))
    return {"saved": saved}


@router.post("/reels/{reel_id}/like", response_model=LikeOut)
def like_reel_endpoint(
    reel_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    liked = toggle_like(db, current_user, LikeCreate(reel_id=reel_id))
    return {"liked": liked}


@router.post("/reels/{reel_id}/save", response_model=SaveOut)
def save_reel_endpoint(
    reel_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    saved = toggle_save(db, current_user, SaveCreate(reel_id=reel_id))
    return {"saved": saved}


@router.post("/users/{followee_id}/follow", response_model=FollowOut)
def follow_endpoint(
    followee_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    following = follow_user(db, current_user, followee_id)
    return {"following": following}


@router.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    post_id: UUID,
    data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data.post_id = post_id
    comment = create_comment(db, current_user, data)
    post = db.query(Post).filter(Post.id == post_id).first()
    if post:
        post.comments_count += 1
        db.commit()
    return {
        "id": str(comment.id),
        "author_id": str(comment.author_id),
        "content": comment.content,
        "likes_count": comment.likes_count,
        "created_at": comment.created_at.isoformat(),
        "is_liked": False,
    }
