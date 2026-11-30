from typing import Optional
from fastapi import FastAPI, Request, Form, Depends, Query
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.config import settings
from app.database import get_db
from app.models import NetflixShow
from app.auth import authenticate_user, create_user

app = FastAPI(title="Netflix Catalog App")
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)
templates = Jinja2Templates(directory="templates")


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("user"):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "error": None, "message": None})


@app.post("/login", response_class=HTMLResponse)
def login_action(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, username.strip(), password)
    if not user:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Неверный логин или пароль", "message": None},
        )
    request.session["user"] = user.username
    return RedirectResponse(url="/", status_code=303)


@app.post("/register", response_class=HTMLResponse)
def register_action(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = create_user(db, username.strip(), password)
    if not user:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Такой логин уже занят", "message": None},
        )
    request.session["user"] = user.username
    return RedirectResponse(url="/", status_code=303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


@app.get("/", response_class=HTMLResponse)
def catalog(
    request: Request,
    q: Optional[str] = Query(default=""),
    show_type: Optional[str] = Query(default=""),
    rating: Optional[str] = Query(default=""),
    category: Optional[str] = Query(default=""),
    year: Optional[str] = Query(default=""),
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    current_user = request.session.get("user")
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)

    query = db.query(NetflixShow)

    if q and q.strip():
        query = query.filter(NetflixShow.title.ilike(f"%{q.strip()}%"))
    if show_type and show_type.strip():
        query = query.filter(NetflixShow.type == show_type.strip())
    if rating and rating.strip():
        query = query.filter(NetflixShow.rating == rating.strip())
    if category and category.strip():
        query = query.filter(NetflixShow.listed_in.ilike(f"%{category.strip()}%"))
    if year and year.strip().isdigit():
        query = query.filter(NetflixShow.release_year == int(year.strip()))

    total_count = query.count()
    per_page = 25
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    page = min(page, total_pages)
    shows = (
        query.order_by(NetflixShow.release_year.desc(), NetflixShow.title.asc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    ratings_list = [
        r[0] for r in db.query(NetflixShow.rating).distinct().order_by(NetflixShow.rating).all()
        if r[0] and r[0] != "Not Specified"
    ]

    raw_categories = db.query(NetflixShow.listed_in).all()
    categories_set = set()
    for row in raw_categories:
        if row[0]:
            for item in row[0].split(","):
                categories_set.add(item.strip())
    categories_list = sorted(categories_set)

    type_stats = dict(
        db.query(NetflixShow.type, func.count(NetflixShow.show_id)).group_by(NetflixShow.type).all()
    )

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "user": current_user,
            "shows": shows,
            "total_count": total_count,
            "page": page,
            "total_pages": total_pages,
            "q": q or "",
            "show_type": show_type or "",
            "rating": rating or "",
            "category": category or "",
            "year": year or "",
            "ratings_list": ratings_list,
            "categories_list": categories_list,
            "type_stats": type_stats,
        },
    )