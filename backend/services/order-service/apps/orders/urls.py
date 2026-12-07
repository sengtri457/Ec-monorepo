from django.urls import path
from apps.orders.views import (
    ShippingMethodListView,
    CheckoutView,
    OrderListView,
    OrderDetailView,
    InternalOrderSummaryView,
    InternalOrderStatusUpdateView,
    InternalOrderExtendReservationView,
    HealthCheckView,
    PublicDeliveryTrackingView,
    OrderDetailDeliveryView,
    RiderLocationUpdateView,
    RiderStatusUpdateView,
    InternalShipmentStatusUpdateView,
    AdminOrderListView,
    AdminOrderDetailView,
    AdminOrderStatusUpdateView,
    AdminDashboardStatsView,
    CustomerOrderCancelView,
    CustomerReturnRequestView,
    AdminReturnListView,
    AdminReturnDetailView,
)

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
    # Admin Order routes (specific paths before <str:order_number>/)
    path('api/v1/orders/admin/', AdminOrderListView.as_view(), name='admin-order-list'),
    path('api/v1/orders/admin/stats/', AdminDashboardStatsView.as_view(), name='admin-dashboard-stats'),
    path('api/v1/orders/admin/returns/', AdminReturnListView.as_view(), name='admin-return-list'),
    path('api/v1/orders/admin/returns/<uuid:return_id>/', AdminReturnDetailView.as_view(), name='admin-return-detail'),
    path('api/v1/orders/admin/<str:order_number>/', AdminOrderDetailView.as_view(), name='admin-order-detail'),
    path('api/v1/orders/admin/<str:order_number>/status/', AdminOrderStatusUpdateView.as_view(), name='admin-order-status-update'),

    path('api/v1/orders/shipping-methods/', ShippingMethodListView.as_view(), name='shipping-methods'),
    path('api/v1/orders/checkout/', CheckoutView.as_view(), name='order-checkout'),
    path('api/v1/orders/', OrderListView.as_view(), name='order-list'),
    path('api/v1/orders/tracking/<str:tracking_number>/', PublicDeliveryTrackingView.as_view(), name='public-delivery-tracking'),
    path('api/v1/orders/tracking/<str:tracking_number>/location/', RiderLocationUpdateView.as_view(), name='rider-location-update'),
    path('api/v1/orders/tracking/<str:tracking_number>/status/', RiderStatusUpdateView.as_view(), name='rider-status-update'),
    path('api/v1/orders/<str:order_number>/', OrderDetailView.as_view(), name='order-detail'),
    path('api/v1/orders/<str:order_number>/delivery/', OrderDetailDeliveryView.as_view(), name='order-detail-delivery'),
    path('api/v1/orders/<str:order_number>/cancel/', CustomerOrderCancelView.as_view(), name='customer-order-cancel'),
    path('api/v1/orders/<str:order_number>/returns/', CustomerReturnRequestView.as_view(), name='customer-order-returns'),

    # Internal service routes
    path('internal/orders/<uuid:order_id>/summary/', InternalOrderSummaryView.as_view(), name='internal-order-summary'),
    path('internal/orders/<uuid:order_id>/status/', InternalOrderStatusUpdateView.as_view(), name='internal-order-status-update'),
    path('internal/orders/<uuid:order_id>/extend-reservation/', InternalOrderExtendReservationView.as_view(), name='internal-order-extend-reservation'),
    path('internal/orders/shipments/<str:tracking_number>/status/', InternalShipmentStatusUpdateView.as_view(), name='internal-shipment-status-update'),
]
