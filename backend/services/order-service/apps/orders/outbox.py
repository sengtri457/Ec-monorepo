from apps.orders.models import Order, OrderOutboxEvent


def enqueue_order_outbox_event(
    order: Order,
    event_type: str,
    *,
    channel: str = "EMAIL",
    recipient: str | None = None,
    subject: str = "",
    message: str = "",
    metadata: dict | None = None,
) -> OrderOutboxEvent:
    """Persist an outbox notification event inside the caller's DB transaction."""
    target_recipient = recipient or order.customer_email or order.customer_phone or "admin-dashboard"
    payload = {
        "order_id": str(order.id),
        "order_number": order.order_number,
        "user_id": order.user_id,
        "channel": channel,
        "event_type": event_type,
        "recipient": target_recipient,
        "subject": subject or f"Clothes EC Order {order.order_number} Update",
        "message": message or f"Order {order.order_number} event: {event_type}",
        "metadata": metadata or {"status": order.status, "payment_status": order.payment_status},
    }
    return OrderOutboxEvent.objects.create(
        aggregate_type="order",
        aggregate_id=str(order.id),
        event_type=event_type,
        payload=payload,
    )
