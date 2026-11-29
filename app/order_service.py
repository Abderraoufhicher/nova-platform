from collections import defaultdict
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Order, OrderItem, Product, Store, User


class OrderServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


ALLOWED_TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


@contextmanager
def _atomic_transaction(db: Session) -> Iterator[None]:
    """Use a savepoint when authentication already opened the request transaction.

    This is essential in the API: get_current_user loads the user using this same
    Session before the endpoint calls the order service. Commit the outer transaction
    after the savepoint succeeds so inventory is durable before returning the response.
    """
    nested = db.in_transaction()
    transaction = db.begin_nested() if nested else db.begin()
    with transaction:
        yield
    db.commit()


def create_order_transaction(db: Session, user: User, store_id: int, note: str | None, items) -> Order:
    """Create an order and reserve stock atomically with row locks and guarded updates."""
    if not items:
        raise OrderServiceError(400, "Order must have items")

    quantities: dict[int, int] = defaultdict(int)
    for item in items:
        if item.qty <= 0:
            raise OrderServiceError(422, "Item quantities must be positive")
        quantities[item.product_id] += item.qty

    try:
        with _atomic_transaction(db):
            store = db.scalar(select(Store).where(Store.id == store_id).with_for_update())
            if store is None or not store.is_approved:
                raise OrderServiceError(404, "Approved store not found")

            products = list(
                db.scalars(
                    select(Product)
                    .where(Product.id.in_(sorted(quantities)), Product.store_id == store_id)
                    .order_by(Product.id)
                    .with_for_update()
                )
            )
            products_by_id = {product.id: product for product in products}
            if len(products_by_id) != len(quantities):
                raise OrderServiceError(400, "One or more products do not belong to this store")

            for product_id, qty in sorted(quantities.items()):
                product = products_by_id[product_id]
                result = db.execute(
                    update(Product)
                    .where(Product.id == product_id, Product.stock_qty >= qty)
                    .values(stock_qty=Product.stock_qty - qty)
                    .execution_options(synchronize_session=False)
                )
                if result.rowcount != 1:
                    raise OrderServiceError(409, f"Insufficient stock for {product.name}")
                # Keep the identity-map object synchronized with the SQL-level update.
                product.stock_qty -= qty

            order = Order(client_id=user.id, store_id=store_id, note=note)
            db.add(order)
            db.flush()
            for product_id, qty in sorted(quantities.items()):
                product = products_by_id[product_id]
                order.items.append(OrderItem(product_id=product_id, qty=qty, unit_price=product.price))
            db.flush()
        return order
    except OrderServiceError:
        raise


def update_order_status_transaction(db: Session, order_id: int, user: User, new_status: str) -> Order:
    """Authorize a transition and restore reserved inventory exactly once on cancel."""
    try:
        with _atomic_transaction(db):
            order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
            if order is None:
                raise OrderServiceError(404, "Order not found")

            store = db.get(Store, order.store_id)
            if user.role == "admin":
                pass
            elif user.role == "store_owner":
                if store is None or store.owner_id != user.id:
                    raise OrderServiceError(403, "Not your store")
            elif user.role == "client":
                if order.client_id != user.id:
                    raise OrderServiceError(403, "Not your order")
                if new_status != "cancelled":
                    raise OrderServiceError(403, "Clients may only cancel their pending orders")
            else:
                raise OrderServiceError(403, "Not enough permissions")

            if new_status not in ALLOWED_TRANSITIONS.get(order.status, set()):
                raise OrderServiceError(409, f"Invalid order transition: {order.status} to {new_status}")

            if new_status == "cancelled":
                items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)))
                product_ids = sorted({item.product_id for item in items})
                products = list(
                    db.scalars(
                        select(Product).where(Product.id.in_(product_ids)).order_by(Product.id).with_for_update()
                    )
                ) if product_ids else []
                products_by_id = {product.id: product for product in products}
                for item in items:
                    product = products_by_id.get(item.product_id)
                    if product is None:
                        raise OrderServiceError(409, "Order inventory record is missing")
                    product.stock_qty += item.qty

            order.status = new_status
            db.flush()
        return order
    except OrderServiceError:
        raise
