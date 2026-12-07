import uuid
import datetime
import secrets
from decimal import Decimal
from django.db import transaction
from django.conf import settings
from rest_framework.exceptions import ValidationError
from apps.orders.models import Order, OrderItem, ShippingMethod, OrderStatusHistory
from apps.orders.client import ProductServiceClient
from apps.orders.outbox import enqueue_order_outbox_event

class CheckoutService:
    @classmethod
    def process_checkout(cls, customer_data: dict, items_data: list, user_id=None, cart=None, skip_reservation=False) -> Order:
        if not items_data:
            raise ValidationError("Cannot checkout with an empty list of items.")

        # 1. Fetch Shipping Method
        shipping_code = customer_data.get('shipping_method', 'phnom_penh_express')
        try:
            shipping_method = ShippingMethod.objects.get(code=shipping_code, is_active=True)
        except ShippingMethod.DoesNotExist:
            shipping_method = ShippingMethod.objects.first()
            if not shipping_method:
                shipping_method = ShippingMethod.objects.create(
                    code='phnom_penh_express',
                    name='Phnom Penh Express (Same Day)',
                    rate_usd=Decimal('2.50'),
                    estimated_delivery_days='Same day'
                )

        # Generate order number before reservation so StockReservation.order_id links cleanly
        today_str = datetime.date.today().strftime('%Y%m%d')
        random_suffix = uuid.uuid4().hex[:6].upper()
        order_number = f"CLO-{today_str}-{random_suffix}"

        # 2. Reserve stock in Product Service (and obtain authoritative catalog prices)
        reservation_id = None
        reserved_by_variant = {}
        if not skip_reservation:
            reserve_items = [
                {"variant_id": item['variant_id'], "quantity": item['quantity']}
                for item in items_data
            ]
            reservation_result = ProductServiceClient.reserve_stock(
                items=reserve_items,
                order_id=order_number
            )
            reservation_id = reservation_result.get('id')
            for res_item in reservation_result.get('items', []):
                reserved_by_variant[int(res_item['variant_id'])] = res_item

        try:
            with transaction.atomic():
                # 3. Calculate financial totals using authoritative product-service prices
                normalized_items = []
                subtotal = Decimal('0.00')
                for item in items_data:
                    variant_id = int(item['variant_id'])
                    qty = int(item['quantity'])
                    if not skip_reservation:
                        auth_item = reserved_by_variant.get(variant_id)
                        if not auth_item or 'unit_price' not in auth_item:
                            raise ValidationError(
                                f"Authoritative pricing missing from product-service for variant {variant_id}."
                            )
                        unit_price = Decimal(str(auth_item['unit_price']))
                        product_title = auth_item.get('product_title') or item.get('product_title', 'Product')
                        product_thumbnail = auth_item.get('product_thumbnail') or item.get('product_thumbnail', '')
                        sku = auth_item.get('sku') or item.get('sku', f"SKU-{variant_id}")
                        size = auth_item.get('size', item.get('size', ''))
                        color = auth_item.get('color', item.get('color', ''))
                    else:
                        unit_price = Decimal(str(item.get('unit_price', '19.99')))
                        product_title = item.get('product_title', 'Product')
                        product_thumbnail = item.get('product_thumbnail', '')
                        sku = item.get('sku', f"SKU-{variant_id}")
                        size = item.get('size', '')
                        color = item.get('color', '')

                    line_total = unit_price * qty
                    subtotal += line_total
                    normalized_items.append({
                        'variant_id': variant_id,
                        'quantity': qty,
                        'unit_price': unit_price,
                        'line_total': line_total,
                        'product_title': product_title,
                        'product_thumbnail': product_thumbnail or '',
                        'sku': sku,
                        'size': size,
                        'color': color,
                    })

                if shipping_method.code == 'phnom_penh_standard' or subtotal >= Decimal('100.00'):
                    shipping_cost = Decimal('0.00')
                else:
                    shipping_cost = shipping_method.rate_usd

                tax_rate = getattr(settings, 'DEFAULT_TAX_RATE', Decimal('0.10'))
                tax = (subtotal * tax_rate).quantize(Decimal('0.01'))
                total_usd = subtotal + shipping_cost + tax

                # 4. Create Order in order_db
                order = Order.objects.create(
                    order_number=order_number,
                    user_id=user_id,
                    guest_access_token=secrets.token_urlsafe(32),
                    stock_reservation_id=reservation_id,
                    customer_name=customer_data['name'],
                    customer_email=customer_data['email'],
                    customer_phone=customer_data['phone'],
                    customer_telegram=customer_data.get('telegram', ''),
                    city_province=customer_data['city_province'],
                    khan_district=customer_data.get('khan_district', ''),
                    sangkat_commune=customer_data.get('sangkat_commune', ''),
                    street_address=customer_data['street_address'],
                    landmark=customer_data.get('landmark', ''),
                    shipping_method=shipping_method,
                    shipping_cost=shipping_cost,
                    subtotal=subtotal,
                    tax=tax,
                    total_usd=total_usd,
                    status='PENDING',
                    payment_status='UNPAID',
                    payment_method=(customer_data.get('payment_method') or 'KHQR').upper(),
                    order_notes=customer_data.get('order_notes', '')
                )

                # 5. Create OrderItem point-in-time snapshots
                for item in normalized_items:
                    OrderItem.objects.create(
                        order=order,
                        variant_id=item['variant_id'],
                        product_title=item['product_title'],
                        product_thumbnail=item['product_thumbnail'],
                        sku=item['sku'],
                        size=item['size'],
                        color=item['color'],
                        unit_price=item['unit_price'],
                        quantity=item['quantity'],
                        line_total=item['line_total']
                    )

                # 6. Record status history & transactional outbox event
                OrderStatusHistory.objects.create(
                    order=order,
                    from_status='',
                    to_status='PENDING',
                    changed_by_user_id=user_id,
                    notes='Order placed via checkout'
                )
                enqueue_order_outbox_event(
                    order,
                    'ORDER_PLACED',
                    subject=f'Order {order.order_number} Received',
                    message=f'Your order {order.order_number} has been placed.',
                )

                # 7. Clear cart items if cart provided
                if cart:
                    variant_ids = [item['variant_id'] for item in items_data]
                    cart.items.filter(variant_id__in=variant_ids).delete()

                return order

        except Exception as e:
            # Compensating transaction: if order creation failed, release the reserved stock
            if reservation_id:
                ProductServiceClient.release_stock(reservation_id)
            raise e
