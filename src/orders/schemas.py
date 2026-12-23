from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from src.orders.models import OrderStatus


class OrderItemResponse(BaseModel):
    """A movie in an order with the price it had when the order was placed."""

    movie_id: int
    name: str
    price_at_order: Decimal


class OrderResponse(BaseModel):
    """An order."""

    id: int
    created_at: datetime
    status: OrderStatus
    total_amount: Decimal
    items: list[OrderItemResponse]


class ExcludedMovie(BaseModel):
    """A movie from the cart that was left out of the order."""

    movie_id: int
    name: str
    reason: str


class OrderCreatedResponse(OrderResponse):
    """A newly created order and the movies that were left out of it."""

    excluded_movies: list[ExcludedMovie]


class OrderListResponse(BaseModel):
    """A page of the user's orders."""

    items: list[OrderResponse]
    page: int
    per_page: int
    total_items: int
    total_pages: int


class AdminOrderResponse(OrderResponse):
    """An order together with its owner, for moderators and administrators."""

    user_id: int
    user_email: str


class AdminOrderListResponse(BaseModel):
    """A page of orders of all users."""

    items: list[AdminOrderResponse]
    page: int
    per_page: int
    total_items: int
    total_pages: int
