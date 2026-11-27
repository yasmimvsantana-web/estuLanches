from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session, selectinload

from app import models
from app.database import Base, engine, get_db
from app.schemas import MenuItemCreate, MenuItemRead, MenuItemUpdate, OrderCreate, OrderRead
from app.services import calculate_order_total


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="EstuLanches", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


@app.get("/api/menu", response_model=list[MenuItemRead])
def list_menu(available_only: bool = False, db: Session = Depends(get_db)):
    query = db.query(models.MenuItem)
    if available_only:
        query = query.filter(models.MenuItem.available.is_(True))
    return query.order_by(models.MenuItem.name).all()


@app.post("/api/menu", response_model=MenuItemRead, status_code=status.HTTP_201_CREATED)
def create_menu_item(item: MenuItemCreate, db: Session = Depends(get_db)):
    if db.query(models.MenuItem).filter(models.MenuItem.name == item.name.strip()).first():
        raise HTTPException(status_code=409, detail="Já existe um item com esse nome.")
    record = models.MenuItem(**item.model_dump(exclude={"name"}), name=item.name.strip())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@app.patch("/api/menu/{item_id}", response_model=MenuItemRead)
def update_menu_item(item_id: int, changes: MenuItemUpdate, db: Session = Depends(get_db)):
    record = db.get(models.MenuItem, item_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Item do cardápio não encontrado.")
    values = changes.model_dump(exclude_unset=True)
    if "name" in values:
        values["name"] = values["name"].strip()
        duplicate = db.query(models.MenuItem).filter(
            models.MenuItem.name == values["name"], models.MenuItem.id != item_id
        ).first()
        if duplicate:
            raise HTTPException(status_code=409, detail="Já existe um item com esse nome.")
    for field, value in values.items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record


@app.delete("/api/menu/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_menu_item(item_id: int, db: Session = Depends(get_db)):
    record = db.get(models.MenuItem, item_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Item do cardápio não encontrado.")
    if db.query(models.OrderItem).filter(models.OrderItem.menu_item_id == item_id).first():
        record.available = False
    else:
        db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/api/orders", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def create_order(order: OrderCreate, db: Session = Depends(get_db)):
    quantities: dict[int, int] = {}
    for line in order.items:
        quantities[line.menu_item_id] = quantities.get(line.menu_item_id, 0) + line.quantity

    menu_items = db.query(models.MenuItem).filter(
        models.MenuItem.id.in_(quantities.keys())
    ).all()
    items_by_id = {item.id: item for item in menu_items}
    missing = [item_id for item_id in quantities if item_id not in items_by_id]
    if missing:
        raise HTTPException(status_code=404, detail=f"Item(ns) não encontrado(s): {missing}.")
    unavailable = [item.name for item in menu_items if not item.available]
    if unavailable:
        raise HTTPException(status_code=409, detail=f"Item(ns) indisponível(is): {unavailable}.")

    total = calculate_order_total(
        (items_by_id[item_id].price, quantity) for item_id, quantity in quantities.items()
    )
    record = models.Order(total=total)
    record.items = [
        models.OrderItem(
            menu_item_id=item_id,
            item_name=items_by_id[item_id].name,
            quantity=quantity,
            unit_price=items_by_id[item_id].price,
        )
        for item_id, quantity in quantities.items()
    ]
    db.add(record)
    db.commit()
    db.refresh(record)
    return db.query(models.Order).options(selectinload(models.Order.items)).filter_by(id=record.id).one()


@app.get("/api/orders", response_model=list[OrderRead])
def list_orders(db: Session = Depends(get_db)):
    return db.query(models.Order).options(selectinload(models.Order.items)).order_by(
        models.Order.created_at.desc(), models.Order.id.desc()
    ).all()


@app.patch("/api/orders/{order_id}/status", response_model=OrderRead)
def update_order_status(order_id: int, new_status: str, db: Session = Depends(get_db)):
    allowed = {"received", "preparing", "ready", "delivered", "cancelled"}
    if new_status not in allowed:
        raise HTTPException(status_code=422, detail=f"Status deve ser um destes: {sorted(allowed)}.")
    record = db.query(models.Order).options(selectinload(models.Order.items)).filter_by(id=order_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Pedido não encontrado.")
    record.status = new_status
    db.commit()
    db.refresh(record)
    return record


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse(url="/static/index.html")


app.mount("/static", StaticFiles(directory="app/static"), name="static")
